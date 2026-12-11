from __future__ import annotations

import errno
import json
import os
import selectors
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engtools.contract import DEFAULT_OUTPUT_LIMIT_BYTES, load_contract
from engtools.paths import resolve_cwd
import engtools.runner as runner_module
from engtools.runner import run_check
ROOT = Path(__file__).resolve().parents[1]


_BASE_CHECK = load_contract(ROOT / "tests" / "fixtures" / "valid-contract.json").checks[0]


def _check(
    argv: tuple[str, ...],
    *,
    cwd: str = ".",
    timeout: float = 3.0,
    output_limit: int | None = 128 * 1024,
    expected: int = 0,
):
    return replace(
        _BASE_CHECK,
        argv=argv,
        cwd=cwd,
        timeout_seconds=timeout,
        output_limit_bytes=output_limit,
        expected_exit_code=expected,
    )


def _pid_state(pid: int) -> str | None:
    try:
        content = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    except FileNotFoundError:
        return None
    fields = content[content.rfind(")") + 1 :].split()
    return fields[0] if fields else None


def _assert_not_live(test: unittest.TestCase, pid: int) -> None:
    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline:
        state = _pid_state(pid)
        if state is None or state in {"Z", "X"}:
            return
        time.sleep(0.02)
    test.fail(f"process {pid} remained live (state={_pid_state(pid)!r})")


def _direct_child_pids() -> set[int]:
    """Return observed direct-child PIDs from Linux /proc process stat records."""
    parent_pid = os.getpid()
    child_pids: set[int] = set()
    for entry in Path("/proc").iterdir():
        if not entry.name.isascii() or not entry.name.isdigit():
            continue
        try:
            stat_text = (entry / "stat").read_text(encoding="ascii")
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError) as exc:
            raise AssertionError(f"cannot inspect process {entry.name}: {exc}") from exc
        closing_paren = stat_text.rfind(")")
        if closing_paren < 0:
            raise AssertionError(f"malformed /proc/{entry.name}/stat")
        fields = stat_text[closing_paren + 1 :].split()
        if len(fields) < 2:
            raise AssertionError(f"short /proc/{entry.name}/stat")
        try:
            process_parent = int(fields[1])
        except ValueError as exc:
            raise AssertionError(f"invalid parent PID in /proc/{entry.name}/stat") from exc
        if process_parent == parent_pid:
            child_pids.add(int(entry.name))
    return child_pids


class RunnerSubprocessTests(unittest.TestCase):
    def test_normal_zero_exit_and_exact_comparison(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            check = _check((sys.executable, "-c", "print('ok')"))
            result = run_check(check, temporary)
        self.assertTrue(result.completed_normally)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.exit_code_matches(0))
        self.assertEqual(result.stdout, b"ok\n")

    def test_execution_metadata_is_complete_and_child_has_new_session(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code = "import os; print(os.getpid() == os.getsid(0))"
            argv = (sys.executable, "-c", code)
            result = run_check(_check(argv), temporary)
        self.assertEqual(result.argv, argv)
        self.assertEqual(result.cwd, str(Path(temporary).resolve()))
        self.assertTrue(result.environment_names)
        self.assertTrue(result.started_at.endswith("Z"))
        self.assertTrue(result.ended_at.endswith("Z"))
        self.assertGreaterEqual(result.duration_seconds, 0)
        self.assertEqual(result.returncode, 0)
        self.assertIsNone(result.signal_number)
        self.assertEqual(result.stdout, b"True\n")
        self.assertIsNone(result.error_reason)
        self.assertFalse(result.timed_out)
        self.assertFalse(result.output_overflow)
        self.assertFalse(result.interrupted)

    def test_exact_expected_nonzero_exit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(
                _check((sys.executable, "-c", "raise SystemExit(7)"), expected=7),
                temporary,
            )
        self.assertTrue(result.exit_code_matches(7))
        self.assertFalse(result.exit_code_matches(8))

    def test_incorrect_nonzero_exit_does_not_match(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(
                _check((sys.executable, "-c", "raise SystemExit(7)"), expected=8),
                temporary,
            )
        self.assertEqual(result.returncode, 7)
        self.assertTrue(result.completed_normally)
        self.assertFalse(result.exit_code_matches(8))

    def test_empty_argument_is_preserved_by_real_child(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(
                _check((sys.executable, "-c", "import sys; print(repr(sys.argv[1]))", "")),
                temporary,
            )
        self.assertEqual(result.stdout, b"''\n")
        self.assertTrue(result.exit_code_matches(0))

    def test_stdout_and_stderr_are_separate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code = "import sys; print('out'); print('err', file=sys.stderr)"
            result = run_check(_check((sys.executable, "-c", code)), temporary)
        self.assertEqual(result.stdout, b"out\n")
        self.assertEqual(result.stderr, b"err\n")

    def test_child_runs_in_explicit_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "work").mkdir()
            result = run_check(
                _check((sys.executable, "-c", "import os; print(os.getcwd())"), cwd="work"),
                root,
            )
        self.assertEqual(result.stdout.decode().strip(), str(root / "work"))
        self.assertEqual(result.cwd, str(root / "work"))

    def test_child_stdin_is_eof(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(
                _check((sys.executable, "-c", "import sys; print(sys.stdin.buffer.read())")),
                temporary,
            )
        self.assertEqual(result.stdout, b"b''\n")

    def test_environment_allowlist_excludes_other_parent_variables(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            values = {
                "PATH": "/usr/bin",
                "HOME": "/tmp/home",
                "LANG": "C",
                "LC_ALL": "C",
                "TMPDIR": "/tmp",
                "SECRET_FOR_TEST": "must-not-inherit",
            }
            code = "import json,os; print(json.dumps(sorted(os.environ)))"
            with mock.patch.dict(os.environ, values, clear=True):
                result = run_check(_check((sys.executable, "-c", code)), temporary)
        child_names = json.loads(result.stdout)
        self.assertEqual(set(child_names), {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR"})
        self.assertEqual(set(result.environment_names), {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR"})
        self.assertNotIn("SECRET_FOR_TEST", child_names)

    def test_absent_path_uses_os_defpath(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with mock.patch.dict(os.environ, {}, clear=True):
                result = run_check(
                    _check((sys.executable, "-c", "import os; print(os.environ['PATH'])")),
                    temporary,
                )
        self.assertEqual(result.stdout.decode().strip(), os.defpath)
        self.assertIn("PATH", result.environment_names)

    def test_relative_path_entry_resolves_from_child_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            work = root / "work"
            binary_dir = work / "bin"
            binary_dir.mkdir(parents=True)
            executable = binary_dir / "et001-tool"
            executable.write_text(f"#!{sys.executable}\nprint('relative-path-ok')\n", encoding="utf-8")
            executable.chmod(0o700)
            with mock.patch.dict(os.environ, {"PATH": "bin"}, clear=True):
                result = run_check(_check(("et001-tool",), cwd="work"), root)
        self.assertTrue(result.exit_code_matches(0), result.error_reason)
        self.assertEqual(result.stdout, b"relative-path-ok\n")

    def test_shell_metacharacters_are_passed_literally(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "should-not-exist"
            argument = f"$(touch {marker}); *"
            code = "import sys; print(sys.argv[1])"
            result = run_check(
                _check((sys.executable, "-c", code, argument)),
                temporary,
            )
        self.assertEqual(result.stdout, (argument + "\n").encode())
        self.assertFalse(marker.exists())

    def test_missing_executable_is_a_launch_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(_check(("engtools-et001-command-that-does-not-exist",)), temporary)
        self.assertIn("launch_failed:FileNotFoundError", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_permission_error_is_a_launch_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            executable = Path(temporary) / "not-executable"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(0o600)
            result = run_check(_check((str(executable),)), temporary)
        self.assertIn("launch_failed:PermissionError", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_signal_termination_never_matches_expected_exit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code = "import os,signal; os.kill(os.getpid(), signal.SIGTERM)"
            result = run_check(_check((sys.executable, "-c", code), expected=15), temporary)
        self.assertEqual(result.signal_number, signal.SIGTERM)
        self.assertIn("signal_terminated", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(15))

    def test_invalid_utf8_is_error_and_raw_bytes_are_retained(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code = "import os; os.write(1, b'\\xff'); os.write(2, b'\\xfe')"
            result = run_check(_check((sys.executable, "-c", code)), temporary)
        self.assertEqual(result.stdout, b"\xff")
        self.assertEqual(result.stderr, b"\xfe")
        self.assertTrue(result.decode_error)
        self.assertIn("invalid_utf8:stdout", result.error_reason or "")
        self.assertIn("invalid_utf8:stderr", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_timeout_cleans_direct_child(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "pid"
            code = "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(20)"
            result = run_check(
                _check((sys.executable, "-c", code, str(marker)), timeout=2.0),
                temporary,
            )
            self.assertTrue(marker.exists())
            child_pid = int(marker.read_text())
            _assert_not_live(self, child_pid)
        self.assertTrue(result.timed_out)
        self.assertIn("timeout", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_simultaneous_stdout_stderr_flood_is_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code = (
                "import os; chunk=b'x'*8192\n"
                "for _ in range(32): os.write(1,chunk); os.write(2,chunk)\n"
            )
            result = run_check(
                _check((sys.executable, "-c", code), output_limit=4096, timeout=2),
                temporary,
            )
        self.assertTrue(result.output_overflow)
        self.assertLessEqual(len(result.stdout), 4096)
        self.assertLessEqual(len(result.stderr), 4096)
        self.assertGreater(len(result.stdout), 0)
        self.assertGreater(len(result.stderr), 0)
        self.assertFalse(result.exit_code_matches(0))

    def test_exact_per_stream_output_limit_is_not_overflow(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code = "import os; os.write(1,b'a'*64); os.write(2,b'b'*64)"
            result = run_check(_check((sys.executable, "-c", code), output_limit=64), temporary)
        self.assertFalse(result.output_overflow)
        self.assertEqual(len(result.stdout), 64)
        self.assertEqual(len(result.stderr), 64)
        self.assertTrue(result.exit_code_matches(0))

    def test_production_default_output_limit_is_exact(self) -> None:
        self.assertEqual(DEFAULT_OUTPUT_LIMIT_BYTES, 4 * 1024 * 1024)
        with tempfile.TemporaryDirectory() as temporary:
            code = f"import os; os.write(1,b'x'*{DEFAULT_OUTPUT_LIMIT_BYTES})"
            result = run_check(
                _check((sys.executable, "-c", code), output_limit=None, timeout=4),
                temporary,
            )
        self.assertFalse(result.output_overflow)
        self.assertEqual(len(result.stdout), DEFAULT_OUTPUT_LIMIT_BYTES)
        self.assertTrue(result.exit_code_matches(0))

    def test_stdout_overflow_is_bounded_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(
                _check((sys.executable, "-c", "import os; os.write(1,b'x'*1000000)"), output_limit=128),
                temporary,
            )
        self.assertTrue(result.output_overflow)
        self.assertLessEqual(len(result.stdout), 128)
        self.assertEqual(result.stderr, b"")
        self.assertFalse(result.exit_code_matches(0))

    def test_stderr_overflow_is_bounded_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = run_check(
                _check((sys.executable, "-c", "import os; os.write(2,b'x'*1000000)"), output_limit=128),
                temporary,
            )
        self.assertTrue(result.output_overflow)
        self.assertLessEqual(len(result.stderr), 128)
        self.assertEqual(result.stdout, b"")
        self.assertFalse(result.exit_code_matches(0))

    def _descendant_check(self, temporary: str, *, close_pipes: bool):
        root = Path(temporary)
        marker = root / "descendant-pid"
        child_code = (
            "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(20)"
        )
        redirect = ",stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL" if close_pipes else ""
        parent_code = (
            "import os,subprocess,sys,time\n"
            f"subprocess.Popen([sys.executable, '-c', {child_code!r}, sys.argv[1]]{redirect})\n"
            "deadline=time.monotonic()+2\n"
            "while not os.path.exists(sys.argv[1]) and time.monotonic()<deadline:\n"
            "    time.sleep(.01)\n"
        )
        return marker, (sys.executable, "-c", parent_code, str(marker))

    def test_parent_exit_with_descendant_holding_pipes_is_error_and_cleans_group(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker, argv = self._descendant_check(temporary, close_pipes=False)
            result = run_check(_check(argv, timeout=4), temporary)
            self.assertTrue(marker.exists())
            _assert_not_live(self, int(marker.read_text()))
        self.assertIn("parent_exited_with_descendants", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_parent_exit_with_descendant_closed_pipes_is_error_and_cleans_group(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker, argv = self._descendant_check(temporary, close_pipes=True)
            result = run_check(_check(argv, timeout=4), temporary)
            self.assertTrue(marker.exists())
            _assert_not_live(self, int(marker.read_text()))
        self.assertIn("parent_exited_with_descendants", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_keyboard_interrupt_cleans_child_and_returns_interrupted_result(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "pid"
            src = ROOT / "src"
            supervisor = r"""
import json, os, signal, sys, threading, time
from dataclasses import replace
from engtools.contract import load_contract
import engtools.runner as runner_module
from engtools.runner import run_check
check = load_contract(sys.argv[1]).checks[0]
check = replace(check, argv=(sys.executable, "-c",
    "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(20)",
    sys.argv[2]), timeout_seconds=10)
original_popen = runner_module.subprocess.Popen
def ready_popen(*args, **kwargs):
    process = original_popen(*args, **kwargs)
    deadline = time.monotonic() + 3
    while not os.path.exists(sys.argv[2]) and time.monotonic() < deadline:
        time.sleep(0.01)
    if not os.path.exists(sys.argv[2]):
        process.kill()
        process.wait(timeout=2)
        raise RuntimeError("child did not publish its readiness marker")
    timer = threading.Timer(0.1, lambda: os.kill(os.getpid(), signal.SIGINT))
    timer.start()
    return process
runner_module.subprocess.Popen = ready_popen
result = run_check(check, sys.argv[3])
print(json.dumps({"interrupted": result.interrupted,
                  "reason": result.error_reason,
                  "marker": sys.argv[2]}))
            """
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    supervisor,
                    str(ROOT / "tests" / "fixtures" / "valid-contract.json"),
                    str(marker),
                    temporary,
                ],
                env={**os.environ, "PYTHONPATH": str(src)},
                capture_output=True,
                text=True,
                timeout=7,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            record = json.loads(completed.stdout)
            self.assertTrue(record["interrupted"], record)
            self.assertIn("interrupted", record["reason"])
            child_pid = int(marker.read_text())
            _assert_not_live(self, child_pid)

    def test_deadline_expiry_during_normal_exit_drain_never_matches(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            original_monotonic = time.monotonic
            clock = [original_monotonic()]
            original_drain = runner_module._drain_ready
            original_popen = runner_module.subprocess.Popen

            def tracked_popen(*args, **kwargs):
                process = original_popen(*args, **kwargs)
                process.wait(timeout=3)
                return process

            def advancing_drain(*args, **kwargs):
                progress = original_drain(*args, **kwargs)
                clock[0] += 1
                return progress

            with (
                mock.patch.object(
                    runner_module,
                    "time",
                    SimpleNamespace(monotonic=lambda: clock[0]),
                ),
                mock.patch.object(runner_module.subprocess, "Popen", side_effect=tracked_popen),
                mock.patch.object(runner_module, "_drain_ready", side_effect=advancing_drain),
            ):
                result = run_check(
                    _check((sys.executable, "-c", "print('drained')"), timeout=0.5),
                    temporary,
                )

        self.assertEqual(result.stdout, b"drained\n")
        self.assertTrue(result.timed_out)
        self.assertIn("timeout", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_unexpected_pipe_read_error_retains_partial_output_and_cleans_child(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "pid"
            code = (
                "import os,sys,time; "
                "open(sys.argv[1],'w').write(str(os.getpid())); "
                "os.write(1,b'partial'); time.sleep(.1); "
                "os.write(1,b'later'); time.sleep(20)"
            )
            original_popen = runner_module.subprocess.Popen
            processes = []

            def tracked_popen(*args, **kwargs):
                process = original_popen(*args, **kwargs)
                processes.append(process)
                return process

            original_read = os.read
            observed_output = False
            stdout_fd: int | None = None

            def failing_read(fd: int, size: int) -> bytes:
                nonlocal observed_output, stdout_fd
                if stdout_fd is None and processes:
                    stdout_fd = processes[0].stdout.fileno()
                if fd == stdout_fd and observed_output:
                    raise OSError(errno.EIO, "injected pipe read failure")
                chunk = original_read(fd, size)
                if fd == stdout_fd and chunk:
                    observed_output = True
                return chunk

            try:
                with (
                    mock.patch.object(runner_module.subprocess, "Popen", side_effect=tracked_popen),
                    mock.patch.object(runner_module.os, "read", side_effect=failing_read),
                ):
                    result = run_check(
                        _check((sys.executable, "-c", code, str(marker)), timeout=4),
                        temporary,
                    )
            finally:
                if processes and processes[0].poll() is None:
                    processes[0].kill()
                    processes[0].wait(timeout=2)

            self.assertTrue(marker.exists())
            child_pid = int(marker.read_text())
            _assert_not_live(self, child_pid)
            self.assertTrue(processes[0].stdout.closed)
            self.assertTrue(processes[0].stderr.closed)

        self.assertEqual(result.stdout, b"partial")
        self.assertIn("pipe_read_failed:stdout", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_nonblocking_would_block_is_not_a_pipe_read_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            original_read = os.read
            stdout_fd: int | None = None
            injected = False

            def one_would_block(fd: int, size: int) -> bytes:
                nonlocal injected, stdout_fd
                if not captured:
                    return original_read(fd, size)
                if stdout_fd is None:
                    stdout_fd = captured[0].stdout.fileno()
                if fd == stdout_fd and not injected:
                    injected = True
                    raise BlockingIOError(errno.EAGAIN, "injected would-block")
                return original_read(fd, size)

            captured = []
            original_popen = runner_module.subprocess.Popen

            def tracked_popen(*args, **kwargs):
                process = original_popen(*args, **kwargs)
                captured.append(process)
                return process

            with (
                mock.patch.object(runner_module.subprocess, "Popen", side_effect=tracked_popen),
                mock.patch.object(runner_module.os, "read", side_effect=one_would_block),
            ):
                result = run_check(
                    _check(
                        (
                            sys.executable,
                            "-c",
                            "import os,time; time.sleep(.05); os.write(1,b'available')",
                        )
                    ),
                    temporary,
                )

        self.assertTrue(injected)
        self.assertEqual(result.stdout, b"available")
        self.assertTrue(result.exit_code_matches(0))

    def test_selector_creation_failure_cleans_child_and_not_unrelated_process(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "pid"
            code = "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(20)"
            unrelated = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(20)"],
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            processes = []
            original_popen = runner_module.subprocess.Popen
            unrelated_survived = False

            def tracked_ready_popen(*args, **kwargs):
                process = original_popen(*args, **kwargs)
                processes.append(process)
                deadline = time.monotonic() + 3
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                if not marker.exists():
                    process.kill()
                    process.wait(timeout=2)
                    raise RuntimeError("test child did not become ready")
                return process

            try:
                with (
                    mock.patch.object(
                        runner_module.subprocess,
                        "Popen",
                        side_effect=tracked_ready_popen,
                    ),
                    mock.patch.object(
                        runner_module.selectors,
                        "DefaultSelector",
                        side_effect=RuntimeError("injected selector creation failure"),
                    ),
                ):
                    result = run_check(
                        _check((sys.executable, "-c", code, str(marker)), timeout=5),
                        temporary,
                    )
                unrelated_survived = unrelated.poll() is None
            finally:
                if processes and processes[0].poll() is None:
                    processes[0].kill()
                    processes[0].wait(timeout=2)
                if unrelated.poll() is None:
                    unrelated.terminate()
                    unrelated.wait(timeout=2)

            self.assertTrue(marker.exists())
            _assert_not_live(self, int(marker.read_text()))
            self.assertTrue(processes[0].stdout.closed)
            self.assertTrue(processes[0].stderr.closed)
            self.assertIn("pipe_setup_failed:selector", result.error_reason or "")
            self.assertTrue(unrelated_survived)
            self.assertFalse(result.exit_code_matches(0))

    def test_partial_pipe_registration_failure_closes_all_streams(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "pid"
            code = "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(20)"
            original_selector = selectors.DefaultSelector
            original_popen = runner_module.subprocess.Popen
            processes = []
            selectors_created = []

            class FailingRegistrationSelector:
                def __init__(self) -> None:
                    self.delegate = original_selector()
                    self.register_count = 0
                    selectors_created.append(self)

                def register(self, *args, **kwargs):
                    self.register_count += 1
                    if self.register_count == 2:
                        raise OSError(errno.EMFILE, "injected registration failure")
                    return self.delegate.register(*args, **kwargs)

                def unregister(self, *args, **kwargs):
                    return self.delegate.unregister(*args, **kwargs)

                def select(self, *args, **kwargs):
                    return self.delegate.select(*args, **kwargs)

                def close(self) -> None:
                    self.delegate.close()

            def tracked_ready_popen(*args, **kwargs):
                process = original_popen(*args, **kwargs)
                processes.append(process)
                deadline = time.monotonic() + 3
                while not marker.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                if not marker.exists():
                    process.kill()
                    process.wait(timeout=2)
                    raise RuntimeError("test child did not become ready")
                return process

            try:
                with (
                    mock.patch.object(runner_module.subprocess, "Popen", side_effect=tracked_ready_popen),
                    mock.patch.object(
                        runner_module.selectors,
                        "DefaultSelector",
                        FailingRegistrationSelector,
                    ),
                ):
                    result = run_check(
                        _check((sys.executable, "-c", code, str(marker)), timeout=5),
                        temporary,
                    )
            finally:
                if processes and processes[0].poll() is None:
                    processes[0].kill()
                    processes[0].wait(timeout=2)

            self.assertTrue(marker.exists())
            _assert_not_live(self, int(marker.read_text()))
            self.assertTrue(processes[0].stdout.closed)
            self.assertTrue(processes[0].stderr.closed)
            self.assertEqual(selectors_created[0].register_count, 2)

        self.assertIn("pipe_setup_failed:stderr", result.error_reason or "")
        self.assertFalse(result.exit_code_matches(0))

    def test_cwd_revalidation_prevents_launch_after_symlink_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as temporary, tempfile.TemporaryDirectory() as outside:
            root = Path(temporary)
            target = root / "work"
            target.mkdir()
            marker = root / "launched"
            check = _check(
                (sys.executable, "-c", "import pathlib,sys; pathlib.Path(sys.argv[1]).touch()", str(marker)),
                cwd="work",
            )
            self.assertEqual(resolve_cwd(root, "work"), target.resolve())
            target.rename(root / "old-work")
            target.symlink_to(outside, target_is_directory=True)
            result = run_check(check, root)
        self.assertIn("cwd_validation:PathValidationError", result.error_reason or "")
        self.assertFalse(marker.exists())
        self.assertFalse(result.exit_code_matches(0))

    def test_repeated_execution_does_not_leak_descriptors_or_children(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            before = len(list(Path("/proc/self/fd").iterdir()))
            children_before = _direct_child_pids()
            results = [
                run_check(_check((sys.executable, "-c", "pass")), temporary)
                for _ in range(12)
            ]
            after = len(list(Path("/proc/self/fd").iterdir()))
            children_after = _direct_child_pids()
        self.assertTrue(all(result.exit_code_matches(0) for result in results))
        self.assertLessEqual(after, before + 1)
        self.assertEqual(children_after, children_before)


if __name__ == "__main__":
    unittest.main()
