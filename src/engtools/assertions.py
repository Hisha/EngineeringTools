"""Independent evaluation of command exit and captured stream assertions."""

from __future__ import annotations

import multiprocessing
import re
import time
from dataclasses import dataclass
from typing import Any

from .models import Check
from .runner import ExecutionResult

REGEX_BATCH_TIMEOUT_SECONDS = 5.0
REGEX_WORKER_REAP_SECONDS = 1.0


@dataclass(frozen=True)
class AssertionEvaluation:
    """A safe-to-render assertion result; captured output is never included."""

    kind: str
    stream: str | None
    pattern: str | None
    outcome: str
    expected: int | None = None
    actual: int | None = None
    diagnostic: str | None = None

    def as_dict(self) -> dict[str, Any]:
        record: dict[str, Any] = {
            "kind": self.kind,
            "stream": self.stream,
            "pattern": self.pattern,
            "outcome": self.outcome,
        }
        if self.expected is not None:
            record["expected"] = self.expected
        if self.actual is not None:
            record["actual"] = self.actual
        if self.diagnostic is not None:
            record["diagnostic"] = self.diagnostic
        return record


class RegexWorkerError(RuntimeError):
    """A regex worker failed or exceeded its bounded check-batch deadline."""

    def __init__(self, diagnostic: str) -> None:
        super().__init__(diagnostic)
        self.diagnostic = diagnostic


def _regex_worker(connection: Any, jobs: tuple[tuple[str, str], ...]) -> None:
    try:
        outcomes = [re.search(pattern, text) is not None for pattern, text in jobs]
        connection.send(("ok", outcomes))
    except BaseException as exc:
        try:
            connection.send(("error", type(exc).__name__))
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        connection.close()


def _stop_worker(process: multiprocessing.Process) -> None:
    if process.is_alive():
        process.terminate()
        process.join(REGEX_WORKER_REAP_SECONDS)
    if process.is_alive():
        process.kill()
        process.join(REGEX_WORKER_REAP_SECONDS)
    else:
        process.join(REGEX_WORKER_REAP_SECONDS)
    if process.is_alive():
        raise RegexWorkerError("regex_worker_reap_failed")


def _run_regex_batch(jobs: tuple[tuple[str, str], ...], timeout: float) -> tuple[bool, ...]:
    if not jobs:
        return ()
    deadline = time.monotonic() + timeout
    receiver = None
    sender = None
    process = None
    try:
        context = multiprocessing.get_context("fork")
        receiver, sender = context.Pipe(duplex=False)
        process = context.Process(target=_regex_worker, args=(sender, jobs), daemon=True)
        process.start()
    except KeyboardInterrupt:
        if sender is not None:
            sender.close()
        if receiver is not None:
            receiver.close()
        if process is not None and process.pid is not None:
            _stop_worker(process)
            process.close()
        raise
    except BaseException as exc:
        if sender is not None:
            sender.close()
        if receiver is not None:
            receiver.close()
        if process is not None:
            if process.pid is not None:
                _stop_worker(process)
            process.close()
        raise RegexWorkerError(f"regex_worker_start_failed:{type(exc).__name__}") from exc

    assert receiver is not None and sender is not None and process is not None
    sender.close()
    try:
        if not receiver.poll(max(0.0, deadline - time.monotonic())):
            _stop_worker(process)
            raise RegexWorkerError("regex_timeout")
        try:
            status, payload = receiver.recv()
        except (EOFError, OSError) as exc:
            raise RegexWorkerError("regex_worker_failed:missing_result") from exc
        process.join(REGEX_WORKER_REAP_SECONDS)
        if process.is_alive():
            _stop_worker(process)
            raise RegexWorkerError("regex_worker_reap_failed")
        if status != "ok":
            raise RegexWorkerError(f"regex_worker_failed:{payload}")
        if type(payload) is not list or len(payload) != len(jobs) or any(
            type(value) is not bool for value in payload
        ):
            raise RegexWorkerError("regex_worker_failed:invalid_result")
        return tuple(payload)
    except KeyboardInterrupt:
        _stop_worker(process)
        raise
    finally:
        receiver.close()
        if process.is_alive():
            _stop_worker(process)
        process.close()


def evaluate_assertions(
    check: Check,
    execution: ExecutionResult,
    *,
    regex_timeout: float = REGEX_BATCH_TIMEOUT_SECONDS,
) -> tuple[tuple[AssertionEvaluation, ...], str | None]:
    """Evaluate every assertion independently, using one bounded regex worker."""
    completed = execution.completed_normally
    exit_matches = execution.exit_code_matches(check.expected_exit_code)
    evaluations: list[AssertionEvaluation] = [
        AssertionEvaluation(
            kind="exit_code",
            stream=None,
            pattern=None,
            outcome="PASS" if exit_matches else ("FAIL" if completed else "ERROR"),
            expected=check.expected_exit_code,
            actual=execution.returncode,
            diagnostic=None if completed else (execution.error_reason or "execution_incomplete"),
        )
    ]

    decoded: dict[str, str | None] = {}
    for stream_name in ("stdout", "stderr"):
        try:
            decoded[stream_name] = getattr(execution, stream_name).decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            decoded[stream_name] = None

    regex_jobs: list[tuple[str, str]] = []
    regex_indexes: list[int] = []
    for stream_name in ("stdout", "stderr"):
        assertions = getattr(check.assertions, stream_name)
        output = decoded[stream_name]
        for kind, patterns in (
            ("contains", assertions.contains),
            ("not_contains", assertions.not_contains),
            ("regex", assertions.regex),
            ("not_regex", assertions.not_regex),
        ):
            for pattern in patterns:
                if output is None:
                    outcome = "ERROR"
                    diagnostic = "invalid_utf8"
                elif kind == "contains":
                    outcome = "PASS" if pattern in output else "FAIL"
                    diagnostic = None
                elif kind == "not_contains":
                    outcome = "FAIL" if pattern in output else "PASS"
                    diagnostic = None
                else:
                    outcome = "PENDING"
                    diagnostic = None
                evaluations.append(
                    AssertionEvaluation(
                        kind=kind,
                        stream=stream_name,
                        pattern=pattern,
                        outcome=outcome,
                        diagnostic=diagnostic,
                    )
                )
                if outcome == "PENDING":
                    regex_jobs.append((pattern, output))
                    regex_indexes.append(len(evaluations) - 1)

    try:
        regex_matches = _run_regex_batch(tuple(regex_jobs), regex_timeout)
    except KeyboardInterrupt:
        for index in regex_indexes:
            current = evaluations[index]
            evaluations[index] = AssertionEvaluation(
                kind=current.kind,
                stream=current.stream,
                pattern=current.pattern,
                outcome="ERROR",
                diagnostic="assertion_evaluation_interrupted",
            )
        return tuple(evaluations), "assertion_evaluation_interrupted"
    except RegexWorkerError as exc:
        for index in regex_indexes:
            current = evaluations[index]
            evaluations[index] = AssertionEvaluation(
                kind=current.kind,
                stream=current.stream,
                pattern=current.pattern,
                outcome="ERROR",
                diagnostic=exc.diagnostic,
            )
        return tuple(evaluations), exc.diagnostic

    for index, matched in zip(regex_indexes, regex_matches, strict=True):
        current = evaluations[index]
        passes = matched if current.kind == "regex" else not matched
        evaluations[index] = AssertionEvaluation(
            kind=current.kind,
            stream=current.stream,
            pattern=current.pattern,
            outcome="PASS" if passes else "FAIL",
        )
    return tuple(evaluations), None


def evaluate_interrupted_assertions(
    check: Check,
    execution: ExecutionResult,
) -> tuple[AssertionEvaluation, ...]:
    """Record assertion outcomes when interrupted during assertion processing."""
    completed = execution.completed_normally
    exit_matches = execution.exit_code_matches(check.expected_exit_code)
    evaluations = [
        AssertionEvaluation(
            kind="exit_code",
            stream=None,
            pattern=None,
            outcome="PASS" if exit_matches else ("FAIL" if completed else "ERROR"),
            expected=check.expected_exit_code,
            actual=execution.returncode,
            diagnostic=None if completed else (execution.error_reason or "execution_incomplete"),
        )
    ]
    for stream_name in ("stdout", "stderr"):
        assertions = getattr(check.assertions, stream_name)
        try:
            output = getattr(execution, stream_name).decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            output = None
        for kind, patterns in (
            ("contains", assertions.contains),
            ("not_contains", assertions.not_contains),
            ("regex", assertions.regex),
            ("not_regex", assertions.not_regex),
        ):
            for pattern in patterns:
                if output is None:
                    outcome, diagnostic = "ERROR", "invalid_utf8"
                elif kind in {"regex", "not_regex"}:
                    outcome, diagnostic = "ERROR", "assertion_evaluation_interrupted"
                else:
                    matched = pattern in output
                    passes = matched if kind == "contains" else not matched
                    outcome, diagnostic = ("PASS" if passes else "FAIL"), None
                evaluations.append(
                    AssertionEvaluation(
                        kind=kind,
                        stream=stream_name,
                        pattern=pattern,
                        outcome=outcome,
                        diagnostic=diagnostic,
                    )
                )
    return tuple(evaluations)


__all__ = [
    "AssertionEvaluation",
    "REGEX_BATCH_TIMEOUT_SECONDS",
    "RegexWorkerError",
    "evaluate_assertions",
    "evaluate_interrupted_assertions",
]
