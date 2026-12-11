from __future__ import annotations

import multiprocessing
import unittest
from unittest import mock

from engtools.assertions import (
    REGEX_BATCH_TIMEOUT_SECONDS,
    RegexWorkerError,
    evaluate_assertions,
)
from engtools.contract import parse_contract
from engtools.models import OutputAssertions, StreamAssertions
from engtools.results import aggregate_results
from engtools.runner import ExecutionResult


def _contract():
    return parse_contract(
        b"""{
          "schema_version":"1.0","assignment_id":"AGG","assignment_version":"1",
          "title":"aggregation","requirements":[
            {"id":"R1","description":"one"},{"id":"R2","description":"two"}],
          "checks":[
            {"id":"C1","description":"one","argv":["true"],"cwd":".",
             "timeout_seconds":1,"expected_exit_code":0,
             "assertions":{"stdout":{"contains":[],"not_contains":[],"regex":[],"not_regex":[]},
                           "stderr":{"contains":[],"not_contains":[],"regex":[],"not_regex":[]}}},
            {"id":"C2","description":"two","argv":["true"],"cwd":".",
             "timeout_seconds":1,"expected_exit_code":0,
             "assertions":{"stdout":{"contains":[],"not_contains":[],"regex":[],"not_regex":[]},
                           "stderr":{"contains":[],"not_contains":[],"regex":[],"not_regex":[]}}}],
          "mappings":[{"requirement_id":"R1","check_id":"C1"},
                      {"requirement_id":"R1","check_id":"C2"},
                      {"requirement_id":"R2","check_id":"C1"}]
        }"""
    )


def _execution(stdout: bytes = b"", stderr: bytes = b"", returncode: int | None = 0, error: str | None = None):
    return ExecutionResult(
        argv=("tool",),
        cwd="/tmp",
        environment_names=("PATH",),
        started_at="2026-01-01T00:00:00Z",
        ended_at="2026-01-01T00:00:01Z",
        duration_seconds=1,
        returncode=returncode,
        signal_number=None,
        stdout=stdout,
        stderr=stderr,
        error_reason=error,
    )


class AssertionTests(unittest.TestCase):
    def test_all_assertion_kinds_are_independent_and_stream_specific(self) -> None:
        from engtools.models import Check

        check = Check(
            id="C",
            description="assertions",
            argv=("tool",),
            cwd=".",
            timeout_seconds=1,
            expected_exit_code=0,
            assertions=OutputAssertions(
                stdout=StreamAssertions(
                    contains=("need",),
                    not_contains=("forbidden",),
                    regex=(r"need\d",),
                    not_regex=(r"missing",),
                ),
                stderr=StreamAssertions(
                    contains=("warning",),
                    not_contains=("fatal",),
                    regex=(r"warn\w+",),
                    not_regex=(r"never",),
                ),
            ),
        )
        evaluated, error = evaluate_assertions(
            check, _execution(b"need7", b"warning!")
        )
        self.assertIsNone(error)
        self.assertEqual([item.outcome for item in evaluated], ["PASS"] * 9)

    def test_wrong_stream_fails_only_the_declared_stream_assertion(self) -> None:
        from engtools.models import Check

        check = Check(
            id="C",
            description="wrong stream",
            argv=("tool",),
            cwd=".",
            timeout_seconds=1,
            expected_exit_code=0,
            assertions=OutputAssertions(
                stdout=StreamAssertions(contains=("stderr-only",)),
                stderr=StreamAssertions(),
            ),
        )
        evaluated, _ = evaluate_assertions(check, _execution(b"", b"stderr-only"))
        self.assertEqual([item.outcome for item in evaluated], ["PASS", "FAIL"])
        self.assertEqual(evaluated[1].stream, "stdout")

    def test_empty_output_is_valid_and_empty_matching_regex_passes(self) -> None:
        from engtools.models import Check

        check = Check(
            id="C",
            description="empty output",
            argv=("tool",),
            cwd=".",
            timeout_seconds=1,
            expected_exit_code=0,
            assertions=OutputAssertions(
                stdout=StreamAssertions(regex=(r"^$",)),
                stderr=StreamAssertions(not_regex=(r"nonempty",)),
            ),
        )
        evaluated, error = evaluate_assertions(check, _execution())
        self.assertIsNone(error)
        self.assertEqual([item.outcome for item in evaluated], ["PASS", "PASS", "PASS"])

    def test_invalid_utf8_marks_output_assertion_error_without_echoing_bytes(self) -> None:
        from engtools.models import Check

        check = Check(
            id="C",
            description="invalid UTF-8",
            argv=("tool",),
            cwd=".",
            timeout_seconds=1,
            expected_exit_code=0,
            assertions=OutputAssertions(
                stdout=StreamAssertions(contains=("text",)),
                stderr=StreamAssertions(),
            ),
        )
        evaluated, _ = evaluate_assertions(check, _execution(b"\xff"))
        self.assertEqual(evaluated[0].outcome, "PASS")
        self.assertEqual(evaluated[1].outcome, "ERROR")
        self.assertEqual(evaluated[1].diagnostic, "invalid_utf8")
        self.assertNotIn(b"\xff", repr(evaluated).encode())

    def test_regex_batch_uses_separately_bounded_worker(self) -> None:
        from engtools.models import Check

        self.assertEqual(REGEX_BATCH_TIMEOUT_SECONDS, 5.0)
        check = Check(
            id="C",
            description="pathological regex",
            argv=("tool",),
            cwd=".",
            timeout_seconds=1,
            expected_exit_code=0,
            assertions=OutputAssertions(
                stdout=StreamAssertions(regex=(r"(a+)+$",)),
                stderr=StreamAssertions(),
            ),
        )
        before = {child.pid for child in multiprocessing.active_children()}
        evaluated, error = evaluate_assertions(
            check,
            _execution(b"a" * 25000 + b"!"),
            regex_timeout=0.1,
        )
        after = {child.pid for child in multiprocessing.active_children()}
        self.assertEqual(error, "regex_timeout")
        self.assertEqual(evaluated[1].outcome, "ERROR")
        self.assertLessEqual(after - before, set())

    def test_regex_worker_start_failure_is_engine_error(self) -> None:
        from engtools.models import Check

        check = Check(
            id="C",
            description="worker error",
            argv=("tool",),
            cwd=".",
            timeout_seconds=1,
            expected_exit_code=0,
            assertions=OutputAssertions(
                stdout=StreamAssertions(regex=("ok",)),
                stderr=StreamAssertions(),
            ),
        )
        with mock.patch("engtools.assertions.multiprocessing.get_context", side_effect=RuntimeError("injected")):
            evaluated, error = evaluate_assertions(check, _execution(b"ok"))
        self.assertEqual(error, "regex_worker_start_failed:RuntimeError")
        self.assertEqual(evaluated[1].outcome, "ERROR")


class AggregationTests(unittest.TestCase):
    def test_precedence_and_shared_check_fanout(self) -> None:
        contract = _contract()
        result = aggregate_results(
            contract,
            {"C1": "FAIL", "C2": "ERROR"},
        )
        self.assertEqual(result.requirement_outcomes, {"R1": "ERROR", "R2": "FAIL"})
        self.assertEqual(result.overall_outcome, "ERROR")

    def test_not_run_precedence_and_unexplained_not_run_overall_error(self) -> None:
        contract = _contract()
        result = aggregate_results(contract, {"C1": "PASS", "C2": "NOT_RUN"})
        self.assertEqual(result.requirement_outcomes, {"R1": "NOT_RUN", "R2": "PASS"})
        self.assertEqual(result.overall_outcome, "ERROR")

    def test_force_error_dominates_failure_and_all_pass(self) -> None:
        contract = _contract()
        result = aggregate_results(
            contract,
            {"C1": "FAIL", "C2": "PASS"},
            force_error=True,
        )
        self.assertEqual(result.overall_outcome, "ERROR")

    def test_rejects_missing_or_unsupported_check_statuses(self) -> None:
        contract = _contract()
        with self.assertRaises(ValueError):
            aggregate_results(contract, {"C1": "PASS"})
        with self.assertRaises(ValueError):
            aggregate_results(contract, {"C1": "BLOCKED", "C2": "PASS"})


if __name__ == "__main__":
    unittest.main()
