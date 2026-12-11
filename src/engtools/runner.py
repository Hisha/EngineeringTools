"""Bounded Linux subprocess execution for validated contract checks."""

from __future__ import annotations

import errno
import os
import selectors
import signal
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from .contract import DEFAULT_OUTPUT_LIMIT_BYTES
from .models import Check
from .paths import PathValidationError, resolve_cwd, validate_root

ENVIRONMENT_ALLOWLIST = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")
SIGTERM_GRACE_SECONDS = 0.5
CLEANUP_TIMEOUT_SECONDS = 1.0
READ_CHUNK_BYTES = 64 * 1024


@dataclass(frozen=True)
class ExecutionResult:
    """Raw execution observation; no output assertions are evaluated here."""

    argv: tuple[str, ...]
    cwd: str
    environment_names: tuple[str, ...]
    started_at: str
    ended_at: str
    duration_seconds: float
    returncode: int | None
    signal_number: int | None
    stdout: bytes
    stderr: bytes
    error_reason: str | None
    timed_out: bool = False
    output_overflow: bool = False
    aggregate_output_overflow: bool = False
    interrupted: bool = False
    decode_error: bool = False

    @property
    def completed_normally(self) -> bool:
        return (
            self.returncode is not None
            and self.returncode >= 0
            and self.error_reason is None
            and not self.timed_out
            and not self.output_overflow
            and not self.aggregate_output_overflow
            and not self.interrupted
            and not self.decode_error
        )

    def exit_code_matches(self, expected: int) -> bool:
        """Return exact comparison only for a normal, trustworthy completion."""
        return type(expected) is int and self.completed_normally and self.returncode == expected


@dataclass
class OutputBudget:
    """Shared raw-byte capture budget for one sequential verification run."""

    limit_bytes: int
    used_bytes: int = 0
    exceeded: bool = False

    @property
    def remaining_bytes(self) -> int:
        return max(0, self.limit_bytes - self.used_bytes)


class _Capture:
    def __init__(self, limit: int, budget: OutputBudget | None = None) -> None:
        self.limit = limit
        self.budget = budget
        self.data = bytearray()
        self.overflow = False
        self.aggregate_overflow = False

    def read_size(self) -> int:
        remaining = self.limit - len(self.data)
        if self.budget is not None:
            remaining = min(remaining, self.budget.remaining_bytes)
        return min(READ_CHUNK_BYTES, remaining + 1)

    def append(self, chunk: bytes) -> None:
        stream_remaining = max(0, self.limit - len(self.data))
        aggregate_remaining = (
            self.budget.remaining_bytes if self.budget is not None else stream_remaining
        )
        remaining = min(stream_remaining, aggregate_remaining)
        if len(chunk) > remaining:
            self.data.extend(chunk[:remaining])
            if self.budget is not None:
                self.budget.used_bytes += remaining
                if aggregate_remaining <= stream_remaining:
                    self.aggregate_overflow = True
                    self.budget.exceeded = True
            if stream_remaining <= aggregate_remaining:
                self.overflow = True
            return
        self.data.extend(chunk)
        if self.budget is not None:
            self.budget.used_bytes += len(chunk)
            if self.budget.used_bytes >= self.budget.limit_bytes:
                self.aggregate_overflow = True
                self.budget.exceeded = True

    @property
    def exceeded(self) -> bool:
        return self.overflow or self.aggregate_overflow


class _PipeReadError(Exception):
    def __init__(self, stream_name: str, cause: OSError) -> None:
        super().__init__(stream_name)
        self.stream_name = stream_name
        self.cause = cause


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _process_group_has_live_members(process_group: int) -> bool:
    """Inspect Linux /proc, excluding zombies that cannot keep pipes/processes alive."""
    proc = Path("/proc")
    try:
        entries = tuple(proc.iterdir())
    except OSError:
        try:
            os.killpg(process_group, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    uncertain = False
    for entry in entries:
        if not entry.name.isascii() or not entry.name.isdigit():
            continue
        try:
            stat_text = (entry / "stat").read_text(encoding="ascii")
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError):
            uncertain = True
            continue
        closing_paren = stat_text.rfind(")")
        if closing_paren < 0:
            uncertain = True
            continue
        fields = stat_text[closing_paren + 1 :].split()
        if len(fields) < 3:
            uncertain = True
            continue
        state = fields[0]
        try:
            group = int(fields[2])
        except ValueError:
            uncertain = True
            continue
        if group == process_group and state not in {"Z", "X"}:
            return True
    if not uncertain:
        return False
    try:
        os.killpg(process_group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _signal_group(process_group: int, signal_number: int) -> bool:
    try:
        os.killpg(process_group, signal_number)
        return True
    except ProcessLookupError:
        return True
    except OSError as exc:
        if exc.errno == errno.ESRCH:
            return True
        return False


def _close_stream(
    selector: selectors.BaseSelector | None,
    stream: BinaryIO,
    active_streams: dict[int, tuple[str, BinaryIO]],
) -> bool:
    failed = False
    try:
        descriptor = stream.fileno()
    except (OSError, ValueError):
        descriptor = None
    if selector is not None and descriptor is not None:
        try:
            selector.unregister(stream)
        except Exception:
            # Closing the descriptor remains necessary after partial setup.
            pass
    if descriptor is not None:
        active_streams.pop(descriptor, None)
    else:
        for key, (_, active_stream) in tuple(active_streams.items()):
            if active_stream is stream:
                active_streams.pop(key, None)
    try:
        stream.close()
    except Exception:
        failed = True
    return failed


def _drain_ready(
    selector: selectors.BaseSelector,
    active_streams: dict[int, tuple[str, BinaryIO]],
    captures: dict[str, _Capture],
    *,
    wait: float = 0.0,
) -> bool:
    """Drain one bounded chunk per ready pipe, returning whether bytes were read."""
    made_progress = False
    active_before = len(active_streams)
    for key, _ in selector.select(wait):
        stream = key.fileobj
        try:
            descriptor = stream.fileno()
        except (OSError, ValueError) as exc:
            registered = next(
                (entry for entry in active_streams.values() if entry[1] is stream),
                None,
            )
            name = registered[0] if registered is not None else "unknown"
            _close_stream(selector, stream, active_streams)
            raise _PipeReadError(
                name,
                OSError(errno.EBADF, "pipe descriptor is unavailable"),
            ) from exc
        registered = active_streams.get(descriptor)
        if registered is None:
            continue
        name, _ = registered
        capture = captures[name]
        try:
            chunk = os.read(descriptor, capture.read_size())
        except BlockingIOError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                continue
            _close_stream(selector, stream, active_streams)
            raise _PipeReadError(name, exc) from exc
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                continue
            _close_stream(selector, stream, active_streams)
            raise _PipeReadError(name, exc) from exc
        if not chunk:
            _close_stream(selector, stream, active_streams)
            continue
        made_progress = True
        capture.append(chunk)
    return made_progress or len(active_streams) != active_before


def _bounded_cleanup(
    process: subprocess.Popen[bytes],
    selector: selectors.BaseSelector | None,
    active_streams: dict[int, tuple[str, BinaryIO]],
    captures: dict[str, _Capture],
) -> bool:
    """Terminate only this process group, reap the direct child, and close pipes."""
    cleanup_failed = False
    process_group = process.pid
    try:
        group_live = _process_group_has_live_members(process_group)
    except Exception:
        cleanup_failed = True
        group_live = process.poll() is None
    if group_live:
        if not _signal_group(process_group, signal.SIGTERM):
            cleanup_failed = True

    grace_deadline = time.monotonic() + SIGTERM_GRACE_SECONDS
    while time.monotonic() < grace_deadline:
        if selector is not None:
            try:
                _drain_ready(
                    selector,
                    active_streams,
                    captures,
                    wait=max(0.0, min(0.02, grace_deadline - time.monotonic())),
                )
            except Exception:
                cleanup_failed = True
        try:
            process_reaped = process.poll() is not None
        except Exception:
            cleanup_failed = True
            process_reaped = False
        try:
            group_live = _process_group_has_live_members(process_group)
        except Exception:
            cleanup_failed = True
            group_live = not process_reaped
        if process_reaped and not group_live:
            break

    try:
        group_live = _process_group_has_live_members(process_group)
    except Exception:
        cleanup_failed = True
        group_live = process.poll() is None
    if group_live and not _signal_group(process_group, signal.SIGKILL):
        cleanup_failed = True

    cleanup_deadline = time.monotonic() + CLEANUP_TIMEOUT_SECONDS
    while time.monotonic() < cleanup_deadline:
        if selector is not None:
            try:
                _drain_ready(
                    selector,
                    active_streams,
                    captures,
                    wait=max(0.0, min(0.02, cleanup_deadline - time.monotonic())),
                )
            except Exception:
                cleanup_failed = True
        try:
            process_reaped = process.poll() is not None
        except Exception:
            cleanup_failed = True
            process_reaped = False
        try:
            group_live = _process_group_has_live_members(process_group)
        except Exception:
            cleanup_failed = True
            group_live = not process_reaped
        if process_reaped and not group_live:
            break

    if process.poll() is None:
        try:
            process.kill()
            process.wait(timeout=0.25)
        except (OSError, subprocess.TimeoutExpired):
            cleanup_failed = True

    for _, stream in tuple(active_streams.values()):
        if _close_stream(selector, stream, active_streams):
            cleanup_failed = True
    return cleanup_failed


def _make_result(
    check: Check,
    cwd_value: str,
    env_names: tuple[str, ...],
    started_at: str,
    started_mono: float,
    process: subprocess.Popen[bytes] | None,
    captures: dict[str, _Capture],
    error_reasons: list[str],
    *,
    timed_out: bool = False,
    interrupted: bool = False,
    aggregate_output_overflow: bool = False,
    deadline: float | None = None,
) -> ExecutionResult:
    ended_mono = time.monotonic()
    ended_at = _utc_now()
    stdout = bytes(captures["stdout"].data)
    stderr = bytes(captures["stderr"].data)
    decode_error = False
    for label, output in (("stdout", stdout), ("stderr", stderr)):
        try:
            output.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            error_reasons.append(f"invalid_utf8:{label}")
            decode_error = True

    if deadline is not None and time.monotonic() >= deadline:
        timed_out = True
    overflow = captures["stdout"].overflow or captures["stderr"].overflow
    if overflow and "output_limit_exceeded" not in error_reasons:
        error_reasons.append("output_limit_exceeded")
    if timed_out and "timeout" not in error_reasons:
        error_reasons.append("timeout")
    if interrupted and "interrupted" not in error_reasons:
        error_reasons.append("interrupted")

    returncode = process.returncode if process is not None else None
    signal_number = -returncode if returncode is not None and returncode < 0 else None
    if signal_number is not None and "signal_terminated" not in error_reasons:
        error_reasons.append("signal_terminated")
    reason = ";".join(dict.fromkeys(error_reasons)) or None
    return ExecutionResult(
        argv=tuple(check.argv),
        cwd=cwd_value,
        environment_names=env_names,
        started_at=started_at,
        ended_at=ended_at,
        duration_seconds=max(0.0, ended_mono - started_mono),
        returncode=returncode,
        signal_number=signal_number,
        stdout=stdout,
        stderr=stderr,
        error_reason=reason,
        timed_out=timed_out,
        output_overflow=overflow,
        aggregate_output_overflow=aggregate_output_overflow,
        interrupted=interrupted,
        decode_error=decode_error,
    )


def run_check(
    check: Check,
    root: str | os.PathLike[str],
    *,
    output_budget: OutputBudget | None = None,
) -> ExecutionResult:
    """Run one validated check with bounded capture and process-group cleanup.

    The monotonic execution deadline begins when Popen returns and includes
    process execution and all pipe draining, including after normal exit.
    """
    started_at = _utc_now()
    started_mono = time.monotonic()
    cwd_value = str(root)
    env_names: tuple[str, ...] = ()
    captures = {
        "stdout": _Capture(
            DEFAULT_OUTPUT_LIMIT_BYTES
            if check.output_limit_bytes is None
            else check.output_limit_bytes,
            output_budget,
        ),
        "stderr": _Capture(
            DEFAULT_OUTPUT_LIMIT_BYTES
            if check.output_limit_bytes is None
            else check.output_limit_bytes,
            output_budget,
        ),
    }

    try:
        canonical_root = validate_root(root)
        resolved_cwd = resolve_cwd(canonical_root, check.cwd)
        cwd_value = str(resolved_cwd)
    except (PathValidationError, OSError, ValueError) as exc:
        return _make_result(
            check,
            cwd_value,
            env_names,
            started_at,
            started_mono,
            None,
            captures,
            [f"cwd_validation:{exc.__class__.__name__}"],
        )

    environment = {
        name: os.environ[name]
        for name in ENVIRONMENT_ALLOWLIST
        if name in os.environ
    }
    if "PATH" not in environment:
        environment["PATH"] = os.defpath
    env_names = tuple(name for name in ENVIRONMENT_ALLOWLIST if name in environment)

    try:
        process = subprocess.Popen(
            check.argv,
            cwd=cwd_value,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            close_fds=True,
            start_new_session=True,
            bufsize=0,
        )
    except (OSError, ValueError) as exc:
        return _make_result(
            check,
            cwd_value,
            env_names,
            started_at,
            started_mono,
            None,
            captures,
            [f"launch_failed:{exc.__class__.__name__}"],
        )

    selector: selectors.BaseSelector | None = None
    active_streams: dict[int, tuple[str, BinaryIO]] = {}
    error_reasons: list[str] = []
    timed_out = False
    interrupted = False
    cleanup_failed = False
    cleanup_attempted = False
    setup_stage: str | None = "pipes"
    deadline = 0.0

    def cleanup_after_error() -> None:
        nonlocal cleanup_attempted, cleanup_failed
        if cleanup_attempted:
            return
        cleanup_attempted = True
        try:
            cleanup_failed = _bounded_cleanup(
                process,
                selector,
                active_streams,
                captures,
            )
        except Exception:
            cleanup_failed = True
        if cleanup_failed and "cleanup_failed" not in error_reasons:
            error_reasons.append("cleanup_failed")

    try:
        assert process.stdout is not None and process.stderr is not None
        setup_stage = "deadline"
        deadline = time.monotonic() + check.timeout_seconds
        setup_stage = "selector"
        selector = selectors.DefaultSelector()
        for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            setup_stage = name
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ)
            active_streams[stream.fileno()] = (name, stream)
        setup_stage = None

        while True:
            if time.monotonic() >= deadline:
                timed_out = True
                error_reasons.append("timeout")
                cleanup_after_error()
                break

            returncode = process.poll()
            if returncode is not None:
                # Drain every ready byte, checking the same deadline throughout.
                while active_streams:
                    if time.monotonic() >= deadline:
                        timed_out = True
                        error_reasons.append("timeout")
                        cleanup_after_error()
                        break
                    made_progress = _drain_ready(selector, active_streams, captures)
                    if captures["stdout"].exceeded or captures["stderr"].exceeded:
                        if output_budget is not None and output_budget.exceeded:
                            error_reasons.append("aggregate_output_budget_exceeded")
                        else:
                            error_reasons.append("output_limit_exceeded")
                        cleanup_after_error()
                        break
                    if time.monotonic() >= deadline:
                        timed_out = True
                        error_reasons.append("timeout")
                        cleanup_after_error()
                        break
                    if not made_progress:
                        break
                if timed_out or captures["stdout"].exceeded or captures["stderr"].exceeded:
                    break
                if time.monotonic() >= deadline:
                    timed_out = True
                    error_reasons.append("timeout")
                    cleanup_after_error()
                    break
                if _process_group_has_live_members(process.pid):
                    error_reasons.append("parent_exited_with_descendants")
                    cleanup_after_error()
                    break
                if active_streams:
                    # With the direct child gone and no in-group writer, an
                    # open pipe indicates an escaped descendant holding it.
                    error_reasons.append("parent_exited_with_open_pipes")
                    cleanup_after_error()
                    break
                if time.monotonic() >= deadline:
                    timed_out = True
                    error_reasons.append("timeout")
                    cleanup_after_error()
                break

            if captures["stdout"].exceeded or captures["stderr"].exceeded:
                if output_budget is not None and output_budget.exceeded:
                    error_reasons.append("aggregate_output_budget_exceeded")
                else:
                    error_reasons.append("output_limit_exceeded")
                cleanup_after_error()
                break

            remaining = deadline - time.monotonic()
            _drain_ready(selector, active_streams, captures, wait=min(0.05, remaining))
            if captures["stdout"].exceeded or captures["stderr"].exceeded:
                if output_budget is not None and output_budget.exceeded:
                    error_reasons.append("aggregate_output_budget_exceeded")
                else:
                    error_reasons.append("output_limit_exceeded")
                cleanup_after_error()
                break
    except KeyboardInterrupt:
        interrupted = True
        error_reasons.append("interrupted")
        cleanup_after_error()
    except _PipeReadError as exc:
        error_reasons.append(
            f"pipe_read_failed:{exc.stream_name}:{exc.cause.__class__.__name__}"
        )
        cleanup_after_error()
    except Exception as exc:
        if setup_stage is not None:
            error_reasons.append(f"pipe_setup_failed:{setup_stage}:{exc.__class__.__name__}")
        else:
            error_reasons.append(f"runner_failed:{exc.__class__.__name__}")
        cleanup_after_error()
    finally:
        for stream in (process.stdout, process.stderr):
            if stream is not None and _close_stream(selector, stream, active_streams):
                cleanup_failed = True
        if selector is not None:
            try:
                selector.close()
            except Exception:
                cleanup_failed = True
        if cleanup_failed and "cleanup_failed" not in error_reasons:
            error_reasons.append("cleanup_failed")

    # Ensure the direct child is reaped within an explicit bound.
    if process.poll() is None:
        try:
            process.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
                process.wait(timeout=0.25)
            except (OSError, subprocess.TimeoutExpired):
                error_reasons.append("reap_failed")
    if _process_group_has_live_members(process.pid):
        error_reasons.append("process_group_cleanup_incomplete")

    return _make_result(
        check,
        cwd_value,
        env_names,
        started_at,
        started_mono,
        process,
        captures,
        error_reasons,
        timed_out=timed_out,
        interrupted=interrupted,
        aggregate_output_overflow=any(
            capture.aggregate_overflow for capture in captures.values()
        ),
        deadline=deadline,
    )


__all__ = [
    "ENVIRONMENT_ALLOWLIST",
    "ExecutionResult",
    "OutputBudget",
    "run_check",
]
