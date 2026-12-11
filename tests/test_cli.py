from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

import engtools.cli as cli_module
from engtools.evidence import EvidenceError, publish_run
from engtools.assertions import RegexWorkerError

REPOSITORY = Path(__file__).resolve().parents[1]
PACKAGE_PATH = str(REPOSITORY / "src")


def _assertions(
    *,
    stdout_contains: list[str] | None = None,
    stdout_not_contains: list[str] | None = None,
    stdout_regex: list[str] | None = None,
    stdout_not_regex: list[str] | None = None,
    stderr_contains: list[str] | None = None,
    stderr_not_contains: list[str] | None = None,
    stderr_regex: list[str] | None = None,
    stderr_not_regex: list[str] | None = None,
) -> dict:
    def stream(contains, not_contains, regex, not_regex):
        return {
            "contains": contains or [],
            "not_contains": not_contains or [],
            "regex": regex or [],
            "not_regex": not_regex or [],
        }

    return {
        "stdout": stream(stdout_contains, stdout_not_contains, stdout_regex, stdout_not_regex),
        "stderr": stream(stderr_contains, stderr_not_contains, stderr_regex, stderr_not_regex),
    }


def _check(identifier: str, code: str, *, cwd: str = ".", expected: int = 0, assertions=None, timeout: float = 3):
    return {
        "id": identifier,
        "description": f"check {identifier}",
        "argv": [sys.executable, "-c", code],
        "cwd": cwd,
        "timeout_seconds": timeout,
        "expected_exit_code": expected,
        "assertions": assertions if assertions is not None else _assertions(),
    }


def _contract(checks: list[dict], *, requirements: list[dict] | None = None, mappings: list[dict] | None = None) -> dict:
    if requirements is None:
        requirements = [{"id": f"R{index}", "description": f"requirement {index}"} for index in range(1, len(checks) + 1)]
    if mappings is None:
        mappings = [
            {"requirement_id": requirement["id"], "check_id": checks[index]["id"]}
            for index, requirement in enumerate(requirements)
        ]
    return {
        "schema_version": "1.0",
        "assignment_id": "CLI_TEST",
        "assignment_version": "1",
        "title": "CLI integration test",
        "requirements": requirements,
        "checks": checks,
        "mappings": mappings,
    }


class CLIFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.target = self.base / "target"
        self.target.mkdir()
        self.evidence = self.base / "evidence"
        self.evidence.mkdir()
        self.contract_path = self.target / "assignment.json"
        self.env = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": PACKAGE_PATH,
        }

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_contract(self, contract: dict) -> None:
        self.contract_path.write_text(json.dumps(contract), encoding="utf-8")

    def command(self, *arguments: str, timeout: float = 20) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "engtools", *arguments],
            cwd=REPOSITORY,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )

    def verify(self, contract: dict) -> tuple[subprocess.CompletedProcess[str], str]:
        self.write_contract(contract)
        completed = self.command(
            "verify",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--evidence-dir",
            str(self.evidence),
        )
        match = re.search(r"^RUN ID: ([0-9a-f-]+)$", completed.stdout, re.MULTILINE)
        self.assertIsNotNone(match, completed.stdout + completed.stderr)
        return completed, match.group(1)

    def report(self, run_id: str) -> subprocess.CompletedProcess[str]:
        return self.command("report", "--run", run_id, "--evidence-dir", str(self.evidence))

    def refresh_manifest(self, run_path: Path) -> None:
        entries = []
        for path in sorted(item for item in run_path.rglob("*") if item.is_file() and item.name != "manifest.json"):
            content = path.read_bytes()
            entries.append(
                {
                    "path": path.relative_to(run_path).as_posix(),
                    "size": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            )
        (run_path / "manifest.json").write_text(
            json.dumps({"artifacts": entries}, indent=2) + "\n",
            encoding="utf-8",
        )

    def make_pass_run(self) -> tuple[str, Path]:
        completed, run_id = self.verify(_contract([_check("C1", "print('private-output')", assertions=_assertions(stdout_contains=["private-output"]))]))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return run_id, self.evidence / run_id


class CLISuccessAndOutcomesTests(CLIFixture):
    def test_production_aggregate_budget_constant(self) -> None:
        self.assertEqual(cli_module.OUTPUT_BUDGET_BYTES, 256 * 1024 * 1024)

    def test_expected_contract_digest_is_checked_by_cli(self) -> None:
        self.write_contract(_contract([_check("C1", "pass")]))
        digest = hashlib.sha256(self.contract_path.read_bytes()).hexdigest()
        valid = self.command(
            "validate",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--expected-contract-sha256",
            digest,
        )
        self.assertEqual(valid.returncode, 0, valid.stderr)
        mismatch = self.command(
            "validate",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--expected-contract-sha256",
            "0" * 64,
        )
        self.assertEqual(mismatch.returncode, 2)
        self.assertIn("digest does not match", mismatch.stderr)

    def test_validate_verify_shared_mapping_and_historical_pass(self) -> None:
        marker = self.target / "count"
        contract = _contract(
            [_check("C1", f"from pathlib import Path; p=Path({str(marker)!r}); p.write_text(str(int(p.read_text())+1) if p.exists() else '1'); print('private-output')", assertions=_assertions(stdout_contains=["private-output"]))],
            requirements=[
                {"id": "R1", "description": "one mapping"},
                {"id": "R2", "description": "shared mapping"},
            ],
            mappings=[
                {"requirement_id": "R1", "check_id": "C1"},
                {"requirement_id": "R2", "check_id": "C1"},
            ],
        )
        self.write_contract(contract)
        validated = self.command("validate", "--contract", str(self.contract_path), "--root", str(self.target))
        self.assertEqual(validated.returncode, 0, validated.stderr)
        self.assertIn("CONTRACT VALID: CLI_TEST (2 requirements, 1 checks)", validated.stdout)
        self.assertFalse(marker.exists(), "validate must not execute a command")

        verified = self.command(
            "verify",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--evidence-dir",
            str(self.evidence),
        )
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(marker.read_text(), "1", "shared check must execute once")
        self.assertNotIn("private-output", verified.stdout + verified.stderr)
        match = re.search(r"^RUN ID: ([0-9a-f-]+)$", verified.stdout, re.MULTILINE)
        self.assertIsNotNone(match)
        run_path = self.evidence / match.group(1)
        self.assertEqual(run_path.stat().st_mode & 0o777, 0o700)
        for artifact in (run_path / "contract.json", run_path / "run.json", run_path / "manifest.json",
                         run_path / "checks" / "C1" / "stdout.log", run_path / "checks" / "C1" / "stderr.log"):
            self.assertEqual(artifact.stat().st_mode & 0o777, 0o600)
        manifest = json.loads((run_path / "manifest.json").read_text())
        self.assertNotIn("manifest.json", [entry["path"] for entry in manifest["artifacts"]])
        run_record = json.loads((run_path / "run.json").read_text())
        self.assertEqual(run_record["requirements"], [{"id": "R1", "outcome": "PASS"}, {"id": "R2", "outcome": "PASS"}])

        # Reporting must use only stored evidence, never launch the command or
        # require the current check/source files to remain present.
        marker.unlink()
        report = self.report(match.group(1))
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertIn("HISTORICAL RUN: PASS", report.stdout)
        self.assertIn("did not re-run verification", report.stdout)
        self.assertEqual(marker.exists(), False)

    def test_each_assertion_kind_and_wrong_stream_failure(self) -> None:
        contract = _contract(
            [
                _check(
                    "C1",
                    "import sys; print('need42'); print('warning!', file=sys.stderr)",
                    assertions=_assertions(
                        stdout_contains=["need"],
                        stdout_not_contains=["forbidden"],
                        stdout_regex=[r"need\d+"],
                        stdout_not_regex=[r"missing"],
                        stderr_contains=["warning"],
                        stderr_not_contains=["fatal"],
                        stderr_regex=[r"warn\w+"],
                        stderr_not_regex=[r"never"],
                    ),
                )
            ]
        )
        passed, _ = self.verify(contract)
        self.assertEqual(passed.returncode, 0, passed.stderr)

        wrong_stream = _contract(
            [
                _check(
                    "C1",
                    "import sys; print('only-stderr', file=sys.stderr)",
                    assertions=_assertions(stdout_contains=["only-stderr"]),
                )
            ]
        )
        failed, run_id = self.verify(wrong_stream)
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertNotIn("only-stderr", failed.stdout + failed.stderr)
        report = self.report(run_id)
        self.assertEqual(report.returncode, 1, report.stderr)
        self.assertIn("HISTORICAL RUN: FAIL", report.stdout)
        self.assertIn("ASSERTION stdout 'only-stderr': FAIL", report.stdout)

    def test_empty_output_regex_and_exact_nonzero_exit(self) -> None:
        contract = _contract(
            [
                _check(
                    "C1",
                    "pass",
                    assertions=_assertions(stdout_regex=[r"^$"], stderr_not_regex=[r"never"]),
                )
            ]
        )
        passed, _ = self.verify(contract)
        self.assertEqual(passed.returncode, 0, passed.stderr)

        exact = _contract([_check("C1", "raise SystemExit(7)", expected=7)])
        exact_run, _ = self.verify(exact)
        self.assertEqual(exact_run.returncode, 0, exact_run.stderr)
        mismatch = _contract([_check("C1", "raise SystemExit(7)", expected=8)])
        mismatched, run_id = self.verify(mismatch)
        self.assertEqual(mismatched.returncode, 1, mismatched.stderr)
        report = self.report(run_id)
        self.assertEqual(report.returncode, 1, report.stderr)
        self.assertIn("actual", json.loads((self.evidence / run_id / "run.json").read_text())["checks"][0]["assertions"][0])

    def test_historical_error_is_explicit_and_returns_three(self) -> None:
        timed = _contract([_check("C1", "import time; time.sleep(10)", timeout=0.1)])
        verified, run_id = self.verify(timed)
        self.assertEqual(verified.returncode, 3, verified.stderr)
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)
        self.assertIn("HISTORICAL RUN: ERROR", report.stdout, report.stderr)

    def test_invalid_utf8_is_cli_engine_error_and_raw_bytes_are_not_echoed(self) -> None:
        contract = _contract(
            [
                _check(
                    "C1",
                    "import os; os.write(1,b'\\xff')",
                    assertions=_assertions(stdout_contains=["text"]),
                )
            ]
        )
        verified, run_id = self.verify(contract)
        self.assertEqual(verified.returncode, 3, verified.stderr)
        self.assertNotIn("Traceback", verified.stderr)
        self.assertNotIn("ÿ", verified.stdout + verified.stderr)
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)

    def test_pathological_regex_times_out_in_actual_cli_worker(self) -> None:
        contract = _contract(
            [
                _check(
                    "C1",
                    "print('a' * 25000 + '!')",
                    assertions=_assertions(stdout_regex=[r"(a+)+$"]),
                )
            ]
        )
        verified, run_id = self.verify(contract)
        self.assertEqual(verified.returncode, 3, verified.stderr)
        record = json.loads((self.evidence / run_id / "run.json").read_text())
        self.assertEqual(record["checks"][0]["assertions"][1]["outcome"], "ERROR")
        self.assertEqual(record["checks"][0]["assertions"][1]["diagnostic"], "regex_timeout")
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)
        self.assertIn("HISTORICAL RUN: ERROR", report.stdout, report.stderr)

    def test_regex_worker_failure_during_verify_is_error(self) -> None:
        contract = _contract(
            [
                _check(
                    "C1",
                    "print('ok')",
                    assertions=_assertions(stdout_regex=["ok"]),
                )
            ]
        )
        self.write_contract(contract)
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO

        stdout = StringIO()
        stderr = StringIO()
        with (
            mock.patch("engtools.assertions._run_regex_batch", side_effect=RegexWorkerError("injected_worker_failure")),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = cli_module.main(
                [
                    "verify", "--contract", str(self.contract_path), "--root", str(self.target),
                    "--evidence-dir", str(self.evidence),
                ]
            )
        self.assertEqual(status, 3, stderr.getvalue())
        self.assertIn("RUN ID:", stdout.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())
        run_id = re.search(r"^RUN ID: ([0-9a-f-]+)$", stdout.getvalue(), re.MULTILINE).group(1)
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)
        self.assertIn("HISTORICAL RUN: ERROR", report.stdout, report.stderr)

    def test_contract_mutation_during_check_publishes_error_evidence(self) -> None:
        code = (
            "from pathlib import Path; import sys; "
            "Path(sys.argv[1]).write_text('{}'); print('ran')"
        )
        contract = _contract([_check("C1", code + f" # {str(self.contract_path)!r}", assertions=_assertions(stdout_contains=["ran"]))])
        # Supply the path as an argv element rather than interpolating Python
        # source, preserving the exact command argument contract.
        contract["checks"][0]["argv"].append(str(self.contract_path))
        verified, run_id = self.verify(contract)
        self.assertEqual(verified.returncode, 3, verified.stderr)
        record = json.loads((self.evidence / run_id / "run.json").read_text())
        self.assertEqual(record["outcome"], "ERROR")
        self.assertIn("contract_changed_before_publication", record["diagnostics"])
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)
        self.assertIn("HISTORICAL RUN: ERROR", report.stdout)

    def test_invalid_later_cwd_prevents_any_command_launch(self) -> None:
        marker = self.target / "launched"
        contract = _contract(
            [
                _check("C1", f"from pathlib import Path; Path({str(marker)!r}).touch()"),
                _check("C2", "pass", cwd="../escape"),
            ]
        )
        self.write_contract(contract)
        result = self.command(
            "verify",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--evidence-dir",
            str(self.evidence),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("CONTRACT INVALID", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(marker.exists())

    def test_missing_later_working_directory_prevents_any_command_launch(self) -> None:
        marker = self.target / "launched"
        contract = _contract(
            [
                _check("C1", f"from pathlib import Path; Path({str(marker)!r}).touch()"),
                _check("C2", "pass", cwd="missing"),
            ]
        )
        self.write_contract(contract)
        result = self.command(
            "verify",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--evidence-dir",
            str(self.evidence),
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn("preflight failed", result.stderr)
        self.assertFalse(marker.exists())

    def test_invalid_invocation_and_root_or_evidence_errors_have_exact_status(self) -> None:
        invalid_args = self.command("validate")
        self.assertEqual(invalid_args.returncode, 2)
        self.assertNotIn("Traceback", invalid_args.stderr)
        contract = _contract([_check("C1", "pass")])
        self.write_contract(contract)
        invalid_root = self.command(
            "validate", "--contract", str(self.contract_path), "--root", str(self.target / "missing")
        )
        self.assertEqual(invalid_root.returncode, 3)
        nested_evidence = self.target / "evidence"
        nested_evidence.mkdir()
        invalid_evidence = self.command(
            "verify",
            "--contract",
            str(self.contract_path),
            "--root",
            str(self.target),
            "--evidence-dir",
            str(nested_evidence),
        )
        self.assertEqual(invalid_evidence.returncode, 3)
        self.assertNotIn("Traceback", invalid_root.stderr + invalid_evidence.stderr)

    def test_aggregate_budget_stops_scheduling_and_records_partial_bytes(self) -> None:
        later = self.target / "later-ran"
        contract = _contract(
            [
                _check("C1", "import os; os.write(1,b'abc')"),
                _check("C2", "import os; os.write(1,b'def')"),
                _check("C3", f"from pathlib import Path; Path({str(later)!r}).touch()"),
            ]
        )
        self.write_contract(contract)
        with mock.patch.object(cli_module, "OUTPUT_BUDGET_BYTES", 5):
            from contextlib import redirect_stderr, redirect_stdout
            from io import StringIO

            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = cli_module.main(
                    [
                        "verify", "--contract", str(self.contract_path), "--root", str(self.target),
                        "--evidence-dir", str(self.evidence),
                    ]
                )
        self.assertEqual(status, 3, stderr.getvalue())
        run_id = re.search(r"^RUN ID: ([0-9a-f-]+)$", stdout.getvalue(), re.MULTILINE).group(1)
        record = json.loads((self.evidence / run_id / "run.json").read_text())
        self.assertEqual(record["raw_output_bytes"], 5)
        self.assertEqual(record["output_budget_bytes"], 5)
        self.assertEqual([entry["outcome"] for entry in record["checks"]], ["PASS", "ERROR", "NOT_RUN"])
        self.assertFalse(later.exists())
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)

    def test_aggregate_budget_exact_boundary_errors_and_run_ids_are_unique(self) -> None:
        contract = _contract([_check("C1", "import os; os.write(1,b'12345')")])
        self.write_contract(contract)
        with mock.patch.object(cli_module, "OUTPUT_BUDGET_BYTES", 5):
            from contextlib import redirect_stderr, redirect_stdout
            from io import StringIO

            first_out, first_err = StringIO(), StringIO()
            with redirect_stdout(first_out), redirect_stderr(first_err):
                first_status = cli_module.main(
                    [
                        "verify", "--contract", str(self.contract_path), "--root", str(self.target),
                        "--evidence-dir", str(self.evidence),
                    ]
                )
            second_out, second_err = StringIO(), StringIO()
            with redirect_stdout(second_out), redirect_stderr(second_err):
                second_status = cli_module.main(
                    [
                        "verify", "--contract", str(self.contract_path), "--root", str(self.target),
                        "--evidence-dir", str(self.evidence),
                    ]
                )
        self.assertEqual(first_status, 3, first_err.getvalue())
        self.assertEqual(second_status, 3, second_err.getvalue())
        first_id = re.search(r"^RUN ID: ([0-9a-f-]+)$", first_out.getvalue(), re.MULTILINE).group(1)
        second_id = re.search(r"^RUN ID: ([0-9a-f-]+)$", second_out.getvalue(), re.MULTILINE).group(1)
        self.assertNotEqual(first_id, second_id)
        self.assertTrue((self.evidence / first_id).is_dir())
        self.assertTrue((self.evidence / second_id).is_dir())
        self.assertEqual((self.evidence / first_id / "checks" / "C1" / "stdout.log").read_bytes(), b"12345")
        report = self.report(first_id)
        self.assertEqual(report.returncode, 3, report.stderr)

    def test_aggregate_budget_below_exact_boundary_passes(self) -> None:
        contract = _contract([_check("C1", "import os; os.write(1,b'1234')")])
        self.write_contract(contract)
        with mock.patch.object(cli_module, "OUTPUT_BUDGET_BYTES", 5):
            from contextlib import redirect_stderr, redirect_stdout
            from io import StringIO

            stdout, stderr = StringIO(), StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = cli_module.main(
                    [
                        "verify", "--contract", str(self.contract_path), "--root", str(self.target),
                        "--evidence-dir", str(self.evidence),
                    ]
                )
        self.assertEqual(status, 0, stderr.getvalue())


class HistoricalIntegrityTests(CLIFixture):
    def _mutate_run(self, run_path: Path, mutation, *, refresh: bool = True) -> None:
        run_file = run_path / "run.json"
        record = json.loads(run_file.read_text(encoding="utf-8"))
        mutation(record)
        run_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        if refresh:
            self.refresh_manifest(run_path)

    def test_report_rejects_missing_extra_and_corrupt_artifacts(self) -> None:
        run_id, run_path = self.make_pass_run()
        (run_path / "checks" / "C1" / "stdout.log").unlink()
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertNotIn("Traceback", result.stderr)

        run_id, run_path = self.make_pass_run()
        (run_path / "unexpected.bin").write_bytes(b"extra")
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)

        run_id, run_path = self.make_pass_run()
        with (run_path / "checks" / "C1" / "stdout.log").open("ab") as output:
            output.write(b"tampered")
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("integrity", result.stderr)

    def test_report_rejects_symlink_special_and_traversal_artifacts(self) -> None:
        run_id, run_path = self.make_pass_run()
        output = run_path / "checks" / "C1" / "stdout.log"
        output.unlink()
        outside = self.base / "outside"
        outside.write_bytes(b"")
        output.symlink_to(outside)
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("symlink", result.stderr)

        run_id, run_path = self.make_pass_run()
        output = run_path / "checks" / "C1" / "stdout.log"
        output.unlink()
        os.mkfifo(output)
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("special", result.stderr)

        run_id, _ = self.make_pass_run()
        result = self.command("report", "--run", "../escape", "--evidence-dir", str(self.evidence))
        self.assertEqual(result.returncode, 3)

    def test_report_rejects_unsupported_schema_wrong_types_and_blocked(self) -> None:
        for mutation in (
            lambda record: record.update(evidence_version=99),
            lambda record: record.update(engine_error="false"),
            lambda record: record.update(outcome="BLOCKED"),
        ):
            run_id, run_path = self.make_pass_run()
            self._mutate_run(run_path, mutation)
            result = self.report(run_id)
            self.assertEqual(result.returncode, 3)
            self.assertIn("REPORT ERROR", result.stderr)
            self.assertNotIn("HISTORICAL RUN", result.stdout)

    def test_report_rejects_recomputed_manifest_with_tampered_labels_or_refs(self) -> None:
        run_id, run_path = self.make_pass_run()
        self._mutate_run(run_path, lambda record: record.update(outcome="FAIL"))
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("inconsistent", result.stderr)

        run_id, run_path = self.make_pass_run()
        self._mutate_run(
            run_path,
            lambda record: record["checks"][0]["execution"].update(stdout_ref="../outside"),
        )
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("unsafe", result.stderr)

    def test_report_rejects_duplicate_json_keys_and_duplicate_manifest_entries(self) -> None:
        run_id, run_path = self.make_pass_run()
        (run_path / "run.json").write_text('{"evidence_version":1,"evidence_version":1}', encoding="utf-8")
        self.refresh_manifest(run_path)
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("duplicate JSON key", result.stderr)

        run_id, run_path = self.make_pass_run()
        manifest_path = run_path / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["artifacts"].append(dict(manifest["artifacts"][0]))
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("duplicate manifest", result.stderr)

        run_id, run_path = self.make_pass_run()
        (run_path / "run.json").write_text("{broken", encoding="utf-8")
        self.refresh_manifest(run_path)
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("malformed", result.stderr)

    def test_report_rejects_inconsistent_execution_metadata(self) -> None:
        run_id, run_path = self.make_pass_run()
        self._mutate_run(
            run_path,
            lambda record: record["checks"][0]["execution"].update(argv=["other"]),
        )
        result = self.report(run_id)
        self.assertEqual(result.returncode, 3)
        self.assertIn("argv disagrees", result.stderr)

    def test_publication_failure_is_engine_error_and_leaves_no_final_run(self) -> None:
        contract = _contract([_check("C1", "print('did-run')")])
        self.write_contract(contract)
        with mock.patch("engtools.evidence._rename_noreplace", side_effect=EvidenceError("injected")):
            from contextlib import redirect_stderr, redirect_stdout
            from io import StringIO

            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = cli_module.main(
                    [
                        "verify", "--contract", str(self.contract_path), "--root", str(self.target),
                        "--evidence-dir", str(self.evidence),
                    ]
                )
        self.assertEqual(status, 3)
        self.assertIn("EVIDENCE ERROR", stderr.getvalue())
        self.assertEqual(list(self.evidence.glob("[0-9a-f]*")), [])

    def test_existing_run_id_is_never_overwritten(self) -> None:
        fixed_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
        existing = self.evidence / str(fixed_id)
        existing.mkdir()
        sentinel = existing / "keep"
        sentinel.write_text("owner data", encoding="utf-8")
        with mock.patch("engtools.evidence.uuid.uuid4", return_value=fixed_id):
            with self.assertRaises(EvidenceError):
                publish_run(
                    self.evidence,
                    {"outcome": "PASS"},
                    b"contract",
                    {},
                )
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "owner data")


class InterruptedRunTests(CLIFixture):
    def test_keyboard_interrupt_cleans_child_and_publishes_error_with_not_run(self) -> None:
        marker = self.target / "ready"
        later = self.target / "later"
        contract = _contract(
            [
                _check(
                    "C1",
                    f"import os,time; from pathlib import Path; Path({str(marker)!r}).write_text(str(os.getpid())); time.sleep(20)",
                    timeout=10,
                ),
                _check("C2", f"from pathlib import Path; Path({str(later)!r}).touch()"),
            ]
        )
        self.write_contract(contract)
        process = subprocess.Popen(
            [
                sys.executable, "-m", "engtools", "verify", "--contract", str(self.contract_path),
                "--root", str(self.target), "--evidence-dir", str(self.evidence),
            ],
            cwd=REPOSITORY,
            env=self.env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            deadline = time.monotonic() + 8
            while not marker.exists() and time.monotonic() < deadline and process.poll() is None:
                time.sleep(0.02)
            self.assertTrue(marker.exists(), "check did not publish its readiness marker")
            child_pid = int(marker.read_text())
            process.send_signal(signal.SIGINT)
            stdout, stderr = process.communicate(timeout=10)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=5)
        self.assertEqual(process.returncode, 3, stderr)
        self.assertFalse(later.exists())
        self.assertTrue(stdout.startswith("RUN ID:"))
        run_id = re.search(r"^RUN ID: ([0-9a-f-]+)$", stdout, re.MULTILINE).group(1)
        record = json.loads((self.evidence / run_id / "run.json").read_text())
        self.assertEqual(record["outcome"], "ERROR")
        self.assertEqual([item["outcome"] for item in record["checks"]], ["ERROR", "NOT_RUN"])
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            try:
                state = Path(f"/proc/{child_pid}/stat").read_text().split(") ", 1)[1].split()[0]
            except FileNotFoundError:
                break
            if state in {"Z", "X"}:
                break
            time.sleep(0.02)
        else:
            self.fail(f"interrupted child {child_pid} remained live")
        report = self.report(run_id)
        self.assertEqual(report.returncode, 3, report.stderr)
        self.assertIn("HISTORICAL RUN: ERROR", report.stdout)


if __name__ == "__main__":
    unittest.main()
