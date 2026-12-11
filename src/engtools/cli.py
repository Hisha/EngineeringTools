"""argparse command line for contract validation, verification, and reporting."""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .assertions import evaluate_assertions, evaluate_interrupted_assertions
from .contract import ContractChangedError, ContractError, load_contract, recheck_contract
from .evidence import EvidenceError, publish_run
from .models import Check, Contract
from .paths import PathValidationError, resolve_cwd, validate_evidence_root, validate_root
from .reporting import ReportError, load_historical_run
from .results import aggregate_results
from .runner import ExecutionResult, OutputBudget, run_check

OUTPUT_BUDGET_BYTES = 256 * 1024 * 1024


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="engtools", description="Run owner-declared engineering checks.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="validate a contract and its target paths")
    validate.add_argument("--contract", required=True, metavar="PATH")
    validate.add_argument("--root", required=True, metavar="PATH")
    validate.add_argument("--expected-contract-sha256", metavar="HEX")

    verify = subparsers.add_parser("verify", help="execute mandatory checks and publish evidence")
    verify.add_argument("--contract", required=True, metavar="PATH")
    verify.add_argument("--root", required=True, metavar="PATH")
    verify.add_argument("--evidence-dir", required=True, metavar="PATH")
    verify.add_argument("--expected-contract-sha256", metavar="HEX")

    report = subparsers.add_parser("report", help="validate and render a historical run")
    report.add_argument("--run", required=True, metavar="RUN_ID")
    report.add_argument("--evidence-dir", required=True, metavar="PATH")
    return parser


def _preflight_contract(
    contract_path: str,
    root_path: str,
    expected_digest: str | None,
    evidence_path: str | None = None,
) -> tuple[Contract, Path, Path | None]:
    contract = load_contract(contract_path, expected_sha256=expected_digest)
    root = validate_root(root_path)
    evidence_root = (
        validate_evidence_root(evidence_path, root) if evidence_path is not None else None
    )
    # Resolve every declared cwd before any child is allowed to start.
    for check in contract.checks:
        resolve_cwd(root, check.cwd)
    return contract, root, evidence_root


def _status_for_assertions(
    execution: ExecutionResult,
    assertion_records: tuple[dict[str, Any], ...],
    regex_error: str | None,
) -> str:
    if execution.error_reason is not None or regex_error is not None:
        return "ERROR"
    if any(item["outcome"] == "ERROR" for item in assertion_records):
        return "ERROR"
    if any(item["outcome"] == "FAIL" for item in assertion_records):
        return "FAIL"
    return "PASS"


def _execution_record(
    execution: ExecutionResult,
    check: Check,
    assertion_records: tuple[dict[str, Any], ...],
    artifacts: dict[str, bytes],
) -> dict[str, Any]:
    stdout_ref = f"checks/{check.id}/stdout.log"
    stderr_ref = f"checks/{check.id}/stderr.log"
    artifacts[stdout_ref] = execution.stdout
    artifacts[stderr_ref] = execution.stderr
    return {
        "argv": list(execution.argv),
        "cwd": execution.cwd,
        "environment_names": list(execution.environment_names),
        "started_at": execution.started_at,
        "ended_at": execution.ended_at,
        "duration_seconds": execution.duration_seconds,
        "returncode": execution.returncode,
        "signal_number": execution.signal_number,
        "error_reason": execution.error_reason,
        "timed_out": execution.timed_out,
        "output_overflow": execution.output_overflow,
        "aggregate_output_overflow": execution.aggregate_output_overflow,
        "interrupted": execution.interrupted,
        "decode_error": execution.decode_error,
        "stdout_ref": stdout_ref,
        "stderr_ref": stderr_ref,
    }


def _failed_execution(check: Check, root: Path, reason: str) -> ExecutionResult:
    now = _utc_now()
    try:
        cwd = str(resolve_cwd(root, check.cwd))
    except (OSError, ValueError):
        cwd = str(root)
    return ExecutionResult(
        argv=check.argv,
        cwd=cwd,
        environment_names=("PATH",),
        started_at=now,
        ended_at=now,
        duration_seconds=0.0,
        returncode=None,
        signal_number=None,
        stdout=b"",
        stderr=b"",
        error_reason=reason,
    )


def _verify(args: argparse.Namespace) -> int:
    try:
        contract, root, evidence_root = _preflight_contract(
            args.contract,
            args.root,
            args.expected_contract_sha256,
            args.evidence_dir,
        )
    except ContractError as exc:
        print(f"CONTRACT INVALID: {exc}", file=sys.stderr)
        return 2
    except (PathValidationError, OSError, ValueError) as exc:
        print(f"ENGINE ERROR: preflight failed ({type(exc).__name__})", file=sys.stderr)
        return 3

    assert evidence_root is not None
    run_started_at = _utc_now()
    budget = OutputBudget(OUTPUT_BUDGET_BYTES)
    check_records: list[dict[str, Any]] = [
        {"id": check.id, "outcome": "NOT_RUN", "execution": None, "assertions": []}
        for check in contract.checks
    ]
    stream_artifacts: dict[str, bytes] = {}
    diagnostics: list[str] = []
    interrupted = False
    engine_error = False

    for index, check in enumerate(contract.checks):
        try:
            execution = run_check(check, root, output_budget=budget)
        except KeyboardInterrupt:
            interrupted = True
            engine_error = True
            diagnostics.append("verification_interrupted")
            break
        except BaseException as exc:
            execution = _failed_execution(check, root, f"engine_error:{type(exc).__name__}")
            engine_error = True
            diagnostics.append(f"check_engine_error:{check.id}:{type(exc).__name__}")

        try:
            evaluations, assertion_error = evaluate_assertions(check, execution)
            assertion_records = tuple(item.as_dict() for item in evaluations)
        except KeyboardInterrupt:
            # The runner has already returned and cleaned its child. Treat the
            # current record as an engine interruption and preserve its bytes.
            interrupted = True
            engine_error = True
            diagnostics.append("assertion_evaluation_interrupted")
            assertion_records = tuple(
                item.as_dict() for item in evaluate_interrupted_assertions(check, execution)
            )
            assertion_error = "assertion_evaluation_interrupted"
        except BaseException as exc:
            assertion_records = tuple()
            assertion_error = f"assertion_engine_error:{type(exc).__name__}"
            engine_error = True
            diagnostics.append(f"assertion_engine_error:{check.id}:{type(exc).__name__}")

        outcome = _status_for_assertions(execution, assertion_records, assertion_error)
        if not assertion_records and assertion_error is not None:
            outcome = "ERROR"
        execution_data = _execution_record(execution, check, assertion_records, stream_artifacts)
        check_records[index] = {
            "id": check.id,
            "outcome": outcome,
            "execution": execution_data,
            "assertions": list(assertion_records),
        }
        if execution.error_reason:
            diagnostics.append(f"check_error:{check.id}:{execution.error_reason}")
        if assertion_error:
            engine_error = True
            diagnostics.append(f"assertion_error:{check.id}:{assertion_error}")
        if assertion_error == "assertion_evaluation_interrupted":
            interrupted = True
            engine_error = True
        if execution.interrupted:
            interrupted = True
            engine_error = True
            diagnostics.append("verification_interrupted")
        if interrupted or budget.exceeded:
            if budget.exceeded:
                engine_error = True
                diagnostics.append("aggregate_output_budget_exceeded")
            break

    check_outcomes = {record["id"]: record["outcome"] for record in check_records}
    aggregate = aggregate_results(
        contract,
        check_outcomes,
        force_error=engine_error or interrupted,
        diagnostics=tuple(dict.fromkeys(diagnostics)),
    )
    run_record = {
        "assignment_id": contract.assignment_id,
        "assignment_version": contract.assignment_version,
        "title": contract.title,
        "contract_sha256": contract.sha256,
        "expected_contract_sha256": contract.expected_sha256,
        "expected_digest_match": True if contract.expected_sha256 is not None else None,
        "supplied_root": os.fspath(args.root),
        "resolved_root": str(root),
        "started_at": run_started_at,
        "ended_at": _utc_now(),
        "outcome": aggregate.overall_outcome,
        "engine_error": engine_error,
        "interrupted": interrupted,
        "diagnostics": list(aggregate.diagnostics),
        "checks": check_records,
        "requirements": [
            {"id": requirement.id, "outcome": aggregate.requirement_outcomes[requirement.id]}
            for requirement in contract.requirements
        ],
        "raw_output_bytes": budget.used_bytes,
        "output_budget_bytes": OUTPUT_BUDGET_BYTES,
    }

    def recheck_before_publish(record: dict[str, Any]) -> None:
        try:
            recheck_contract(contract)
        except ContractChangedError:
            record["engine_error"] = True
            record["outcome"] = "ERROR"
            record["diagnostics"] = list(
                dict.fromkeys([*record["diagnostics"], "contract_changed_before_publication"])
            )
        run_record.update(record)

    try:
        run_id, run_path = publish_run(
            evidence_root,
            run_record,
            contract.raw_bytes,
            stream_artifacts,
            before_publish=recheck_before_publish,
        )
    except EvidenceError as exc:
        print(f"EVIDENCE ERROR: {exc}", file=sys.stderr)
        return 3

    print(f"RUN ID: {run_id}")
    outcome = run_record["outcome"]
    print(f"OVERALL OUTCOME: {outcome}")
    print(f"EVIDENCE: {run_path}")
    return {"PASS": 0, "FAIL": 1, "ERROR": 3}[outcome]


def _validate(args: argparse.Namespace) -> int:
    try:
        contract, _, _ = _preflight_contract(
            args.contract,
            args.root,
            args.expected_contract_sha256,
        )
    except ContractError as exc:
        print(f"CONTRACT INVALID: {exc}", file=sys.stderr)
        return 2
    except (PathValidationError, OSError, ValueError) as exc:
        print(f"ENGINE ERROR: preflight failed ({type(exc).__name__})", file=sys.stderr)
        return 3
    print(
        f"CONTRACT VALID: {contract.assignment_id} "
        f"({len(contract.requirements)} requirements, {len(contract.checks)} checks)"
    )
    return 0


def _render_report(args: argparse.Namespace) -> int:
    try:
        record, contract, run_path = load_historical_run(args.evidence_dir, args.run)
    except ReportError as exc:
        print(f"REPORT ERROR: {exc}", file=sys.stderr)
        return 3
    except (OSError, ValueError, TypeError) as exc:
        print(f"REPORT ERROR: invalid evidence ({type(exc).__name__})", file=sys.stderr)
        return 3

    outcome = record["outcome"]
    if outcome == "PASS":
        message = (
            f"HISTORICAL RUN: PASS — declared checks passed at {record['ended_at']}; "
            "this report did not re-run verification"
        )
    elif outcome == "FAIL":
        message = "HISTORICAL RUN: FAIL — checks failed; this report did not re-run verification"
    else:
        message = "HISTORICAL RUN: ERROR — evidence records an engine error; this report did not re-run verification"
    print(message)
    print(f"ASSIGNMENT: {contract.assignment_id} {contract.assignment_version} — {contract.title}")
    print(f"RUN ID: {record['run_id']}")
    print(f"EVIDENCE: {run_path}")
    for requirement in record["requirements"]:
        print(f"REQUIREMENT {requirement['id']}: {requirement['outcome']}")
    for check in record["checks"]:
        print(f"CHECK {check['id']}: {check['outcome']}")
        for assertion in check["assertions"]:
            if assertion["outcome"] != "PASS":
                description = assertion.get("pattern") or assertion["kind"]
                stream = assertion.get("stream")
                where = f" {stream}" if stream else ""
                print(f"  ASSERTION{where} {description!r}: {assertion['outcome']}")
        execution = check["execution"]
        if execution is not None:
            print(f"  STDOUT: {execution['stdout_ref']}")
            print(f"  STDERR: {execution['stderr_ref']}")
    return {"PASS": 0, "FAIL": 1, "ERROR": 3}[outcome]


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return _validate(args)
        if args.command == "verify":
            return _verify(args)
        return _render_report(args)
    except KeyboardInterrupt:
        print("ENGINE ERROR: operation interrupted", file=sys.stderr)
        return 3
    except Exception as exc:
        diagnostic_id = uuid.uuid4().hex[:12]
        print(
            f"ENGINE ERROR: internal failure [{diagnostic_id}] ({type(exc).__name__})",
            file=sys.stderr,
        )
        return 3


__all__ = ["OUTPUT_BUDGET_BYTES", "main"]
