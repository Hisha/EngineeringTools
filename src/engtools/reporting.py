"""Strict validation and rendering of historical, non-executable evidence."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from .assertions import evaluate_assertions
from .contract import MAX_CONTRACT_BYTES, parse_contract
from .evidence import EVIDENCE_VERSION, valid_run_id
from .models import Contract
from .results import AggregatedResults, aggregate_results
from .runner import ExecutionResult

MAX_METADATA_BYTES = 32 * 1024 * 1024
MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_TOTAL_OUTPUT_BYTES = 256 * 1024 * 1024
MAX_STREAM_BYTES = 64 * 1024 * 1024
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)
_ENVIRONMENT_NAMES = {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR"}


class ReportError(ValueError):
    """Malformed, unsupported, or inconsistent historical evidence."""


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ReportError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise ReportError(f"non-finite JSON value {value!r}")


def _strict_json(raw: bytes, label: str) -> Any:
    try:
        text = raw.decode("utf-8", errors="strict")
        document = json.loads(
            text,
            object_pairs_hook=_object_pairs,
            parse_constant=_reject_constant,
        )
    except ReportError:
        raise
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ReportError(f"{label}: malformed strict UTF-8 JSON") from exc
    _validate_json_values(document, label)
    return document


def _validate_json_values(value: Any, path: str) -> None:
    pending = [(value, path, 0)]
    while pending:
        current, current_path, depth = pending.pop()
        if depth > 64:
            raise ReportError(f"{current_path}: metadata nesting exceeds limit")
        if type(current) is str:
            try:
                current.encode("utf-8", errors="strict")
            except UnicodeEncodeError as exc:
                raise ReportError(f"{current_path}: invalid Unicode string") from exc
        elif type(current) is list:
            pending.extend(
                (item, f"{current_path}[{index}]", depth + 1)
                for index, item in enumerate(current)
            )
        elif type(current) is dict:
            for key, item in current.items():
                pending.append((key, f"{current_path}.<key>", depth + 1))
                pending.append((item, f"{current_path}.{key}", depth + 1))


def _require_object(value: Any, fields: set[str], label: str) -> dict[str, Any]:
    if type(value) is not dict or set(value) != fields:
        raise ReportError(f"{label}: wrong object fields")
    return value


def _require_string(value: Any, label: str, *, nonempty: bool = True, max_length: int = 1_000_000) -> str:
    if type(value) is not str or (nonempty and not value) or len(value) > max_length:
        raise ReportError(f"{label}: invalid string")
    return value


def _require_bool(value: Any, label: str) -> bool:
    if type(value) is not bool:
        raise ReportError(f"{label}: expected boolean")
    return value


def _require_int(value: Any, label: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ReportError(f"{label}: invalid integer")
    return value


def _require_number(value: Any, label: str, minimum: float = 0.0) -> float:
    if type(value) not in (int, float) or value < minimum:
        raise ReportError(f"{label}: invalid number")
    try:
        finite = math.isfinite(value)
    except OverflowError as exc:
        raise ReportError(f"{label}: invalid number") from exc
    if not finite:
        raise ReportError(f"{label}: invalid number")
    return float(value)


def _validate_timestamp(value: Any, label: str) -> None:
    text = _require_string(value, label, max_length=64)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReportError(f"{label}: invalid timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReportError(f"{label}: timestamp must include a timezone")


def _read_regular(path: Path, maximum: int, label: str) -> bytes:
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0),
        )
    except OSError as exc:
        raise ReportError(f"{label}: cannot open regular file") from exc
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ReportError(f"{label}: not a regular file")
        chunks: list[bytes] = []
        total = 0
        while total <= maximum:
            chunk = os.read(descriptor, min(65536, maximum + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > maximum:
            raise ReportError(f"{label}: exceeds bounded size")
        return b"".join(chunks)
    except OSError as exc:
        raise ReportError(f"{label}: bounded read failed") from exc
    finally:
        os.close(descriptor)


def _inventory(directory: Path) -> tuple[set[str], set[str]]:
    files: set[str] = set()
    directories: set[str] = set()
    stack = [(directory, "")]
    entries_seen = 0
    while stack:
        current, relative = stack.pop()
        try:
            entries = os.scandir(current)
        except OSError as exc:
            raise ReportError("run directory cannot be inspected") from exc
        with entries:
            for entry in entries:
                entries_seen += 1
                if entries_seen > 40_004:
                    raise ReportError("run directory contains too many entries")
                name = entry.name
                rel = f"{relative}/{name}" if relative else name
                if len(rel) > 512:
                    raise ReportError("artifact path exceeds metadata bounds")
                try:
                    mode = entry.stat(follow_symlinks=False).st_mode
                except OSError as exc:
                    raise ReportError(f"artifact {rel!r} cannot be inspected") from exc
                if stat.S_ISLNK(mode):
                    raise ReportError(f"symlink artifact {rel!r} is forbidden")
                if stat.S_ISDIR(mode):
                    if rel.count("/") >= 2:
                        raise ReportError(f"unexpected directory depth at {rel!r}")
                    directories.add(rel)
                    stack.append((Path(entry.path), rel))
                elif stat.S_ISREG(mode):
                    files.add(rel)
                else:
                    raise ReportError(f"special artifact {rel!r} is forbidden")
    return files, directories


def _validate_relative_artifact(value: Any) -> str:
    path = _require_string(value, "manifest artifact path", max_length=256)
    pure = PurePosixPath(path)
    if (
        pure.is_absolute()
        or "\\" in path
        or any(part in {"", ".", ".."} for part in path.split("/"))
        or pure.as_posix() != path
    ):
        raise ReportError("manifest contains unsafe artifact path")
    return path


def _expected_cwd(root: str, cwd: str) -> str:
    if cwd == ".":
        return root
    return str(Path(root).joinpath(*cwd.split("/")))


def _validate_execution(
    execution: Any,
    check: Any,
    root: str,
    aggregate_budget: int,
    allow_interrupted_regex: bool,
    output_paths: dict[str, bytes],
    output_size: list[int],
) -> tuple[ExecutionResult, tuple[dict[str, Any], ...], str | None]:
    fields = {
        "argv", "cwd", "environment_names", "started_at", "ended_at",
        "duration_seconds", "returncode", "signal_number", "error_reason",
        "timed_out", "output_overflow", "aggregate_output_overflow",
        "interrupted", "decode_error", "stdout_ref", "stderr_ref",
    }
    data = _require_object(execution, fields, f"check {check.id} execution")
    if data["argv"] != list(check.argv):
        raise ReportError(f"check {check.id}: argv disagrees with contract")
    cwd = _require_string(data["cwd"], f"check {check.id} cwd", max_length=4096)
    if cwd != _expected_cwd(root, check.cwd):
        raise ReportError(f"check {check.id}: cwd disagrees with contract/root")
    names = data["environment_names"]
    if (
        type(names) is not list
        or any(type(name) is not str or name not in _ENVIRONMENT_NAMES for name in names)
        or len(names) != len(set(names))
        or "PATH" not in names
    ):
        raise ReportError(f"check {check.id}: invalid environment metadata")
    _validate_timestamp(data["started_at"], f"check {check.id} start time")
    _validate_timestamp(data["ended_at"], f"check {check.id} end time")
    duration = _require_number(data["duration_seconds"], f"check {check.id} duration")
    returncode = data["returncode"]
    if returncode is not None:
        returncode = _require_int(returncode, f"check {check.id} return code", -255, 255)
    signal_number = data["signal_number"]
    if signal_number is not None:
        signal_number = _require_int(signal_number, f"check {check.id} signal", 1, 64)
    if (returncode is not None and returncode < 0 and signal_number != -returncode) or (
        returncode is not None and returncode >= 0 and signal_number is not None
    ):
        raise ReportError(f"check {check.id}: inconsistent return code/signal")
    error_reason = data["error_reason"]
    if error_reason is not None:
        error_reason = _require_string(error_reason, f"check {check.id} error reason", max_length=4096)
    flags = {
        key: _require_bool(data[key], f"check {check.id} {key}")
        for key in ("timed_out", "output_overflow", "aggregate_output_overflow", "interrupted", "decode_error")
    }
    if any(flags.values()) and error_reason is None:
        raise ReportError(f"check {check.id}: error flags lack an execution diagnostic")
    if error_reason is None and (returncode is None or returncode < 0):
        raise ReportError(f"check {check.id}: normal execution lacks normal exit")

    stdout_ref = _validate_relative_artifact(data["stdout_ref"])
    stderr_ref = _validate_relative_artifact(data["stderr_ref"])
    expected_stdout = f"checks/{check.id}/stdout.log"
    expected_stderr = f"checks/{check.id}/stderr.log"
    if stdout_ref != expected_stdout or stderr_ref != expected_stderr:
        raise ReportError(f"check {check.id}: invalid stream references")
    stdout = output_paths[stdout_ref]
    stderr = output_paths[stderr_ref]
    per_stream_limit = check.output_limit_bytes
    if per_stream_limit is None:
        from .contract import DEFAULT_OUTPUT_LIMIT_BYTES

        per_stream_limit = DEFAULT_OUTPUT_LIMIT_BYTES
    if len(stdout) > per_stream_limit or len(stderr) > per_stream_limit:
        raise ReportError(f"check {check.id}: stream exceeds contract capture limit")
    output_size[0] += len(stdout) + len(stderr)
    if output_size[0] > MAX_TOTAL_OUTPUT_BYTES:
        raise ReportError("raw output exceeds historical evidence limit")
    if flags["output_overflow"] and max(len(stdout), len(stderr)) != per_stream_limit:
        raise ReportError(f"check {check.id}: inconsistent per-stream overflow flag")
    if output_size[0] > aggregate_budget:
        raise ReportError("raw output exceeds recorded aggregate output budget")
    if flags["aggregate_output_overflow"] and output_size[0] != aggregate_budget:
        raise ReportError(f"check {check.id}: inconsistent aggregate overflow flag")

    decode_error = False
    for output in (stdout, stderr):
        try:
            output.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            decode_error = True
    if flags["decode_error"] != decode_error:
        raise ReportError(f"check {check.id}: inconsistent UTF-8 error flag")

    result = ExecutionResult(
        argv=tuple(data["argv"]),
        cwd=cwd,
        environment_names=tuple(names),
        started_at=data["started_at"],
        ended_at=data["ended_at"],
        duration_seconds=duration,
        returncode=returncode,
        signal_number=signal_number,
        stdout=stdout,
        stderr=stderr,
        error_reason=error_reason,
        timed_out=flags["timed_out"],
        output_overflow=flags["output_overflow"],
        aggregate_output_overflow=flags["aggregate_output_overflow"],
        interrupted=flags["interrupted"],
        decode_error=flags["decode_error"],
    )
    try:
        evaluated, assertion_error = evaluate_assertions(check, result)
    except KeyboardInterrupt as exc:
        raise ReportError("historical regex validation was interrupted") from exc
    assertion_records = tuple(item.as_dict() for item in evaluated)
    return result, assertion_records, assertion_error


def _assertions_match(
    stored: Any,
    recomputed: tuple[dict[str, Any], ...],
    *,
    allowed_regex_errors: set[str],
) -> bool:
    if type(stored) is not list or len(stored) != len(recomputed):
        return False
    for saved, current in zip(stored, recomputed, strict=True):
        if saved == current:
            continue
        if type(saved) is not dict:
            return False
        kind = saved.get("kind")
        diagnostic = saved.get("diagnostic")
        if (
            type(kind) is not str
            or kind not in {"regex", "not_regex"}
            or saved.get("stream") != current.get("stream")
            or saved.get("pattern") != current.get("pattern")
            or saved.get("outcome") != "ERROR"
            or type(diagnostic) is not str
            or diagnostic not in allowed_regex_errors
            or set(saved) != {"kind", "stream", "pattern", "outcome", "diagnostic"}
        ):
            return False
    return True


def load_historical_run(
    evidence_directory: str | os.PathLike[str],
    run_id: str,
) -> tuple[dict[str, Any], Contract, Path]:
    """Validate all evidence and recompute outcomes without touching source files."""
    if not valid_run_id(run_id):
        raise ReportError("run ID must be a canonical lowercase UUID4")
    try:
        supplied_root = Path(evidence_directory)
        root_metadata = supplied_root.lstat()
    except (OSError, TypeError, ValueError) as exc:
        raise ReportError("evidence directory cannot be inspected") from exc
    if stat.S_ISLNK(root_metadata.st_mode) or not stat.S_ISDIR(root_metadata.st_mode):
        raise ReportError("evidence directory must be a non-symlink directory")
    root = supplied_root.resolve(strict=True)
    run_path = root / run_id
    try:
        run_metadata = run_path.lstat()
    except OSError as exc:
        raise ReportError("historical run does not exist") from exc
    if stat.S_ISLNK(run_metadata.st_mode) or not stat.S_ISDIR(run_metadata.st_mode):
        raise ReportError("historical run must be a non-symlink directory")

    files, directories = _inventory(run_path)
    if "manifest.json" not in files:
        raise ReportError("manifest.json is missing")
    manifest = _strict_json(_read_regular(run_path / "manifest.json", MAX_MANIFEST_BYTES, "manifest"), "manifest")
    manifest_object = _require_object(manifest, {"artifacts"}, "manifest")
    entries = manifest_object["artifacts"]
    if type(entries) is not list or len(entries) > 20_002:
        raise ReportError("manifest artifacts must be a bounded array")

    manifest_data: dict[str, tuple[int, str]] = {}
    for index, entry in enumerate(entries):
        item = _require_object(entry, {"path", "size", "sha256"}, f"manifest[{index}]")
        path = _validate_relative_artifact(item["path"])
        if path in manifest_data:
            raise ReportError(f"duplicate manifest artifact {path!r}")
        size = _require_int(item["size"], f"manifest[{index}] size", 0, MAX_TOTAL_OUTPUT_BYTES)
        digest = _require_string(item["sha256"], f"manifest[{index}] sha256", max_length=64)
        if _SHA256.fullmatch(digest) is None:
            raise ReportError(f"manifest[{index}]: invalid SHA-256")
        manifest_data[path] = (size, digest)
    if set(manifest_data) != files - {"manifest.json"}:
        raise ReportError("manifest and on-disk artifact sets differ")

    raw_contract = _read_regular(run_path / "contract.json", MAX_CONTRACT_BYTES, "contract.json")
    run_record = _strict_json(_read_regular(run_path / "run.json", MAX_METADATA_BYTES, "run.json"), "run.json")
    top_fields = {
        "evidence_version", "run_id", "assignment_id", "assignment_version", "title",
        "contract_sha256", "expected_contract_sha256", "expected_digest_match",
        "supplied_root", "resolved_root", "started_at", "ended_at", "outcome",
        "engine_error", "interrupted", "diagnostics", "checks", "requirements",
        "raw_output_bytes", "output_budget_bytes",
    }
    record = _require_object(run_record, top_fields, "run record")
    if type(record["evidence_version"]) is not int or record["evidence_version"] != EVIDENCE_VERSION:
        raise ReportError("unsupported evidence version")
    if record["run_id"] != run_id:
        raise ReportError("run ID does not match directory")

    try:
        contract = parse_contract(raw_contract)
    except (ValueError, TypeError) as exc:
        raise ReportError("contract snapshot is invalid") from exc
    digest = hashlib.sha256(raw_contract).hexdigest()
    if record["contract_sha256"] != digest:
        raise ReportError("contract snapshot digest mismatch")
    expected_digest = record["expected_contract_sha256"]
    expected_match = record["expected_digest_match"]
    if expected_digest is None:
        if expected_match is not None:
            raise ReportError("unexpected expected-digest comparison")
    else:
        if type(expected_digest) is not str or _SHA256.fullmatch(expected_digest) is None:
            raise ReportError("invalid expected contract digest")
        if expected_digest != digest or expected_match is not True:
            raise ReportError("expected contract digest comparison is inconsistent")

    for field, expected in (
        ("assignment_id", contract.assignment_id),
        ("assignment_version", contract.assignment_version),
        ("title", contract.title),
    ):
        if record[field] != expected:
            raise ReportError(f"{field} disagrees with contract snapshot")
    supplied_root = _require_string(record["supplied_root"], "supplied root", max_length=4096)
    resolved_root = _require_string(record["resolved_root"], "resolved root", max_length=4096)
    if not Path(resolved_root).is_absolute() or ".." in Path(resolved_root).parts:
        raise ReportError("resolved root is not a canonical absolute path")
    _validate_timestamp(record["started_at"], "run start time")
    _validate_timestamp(record["ended_at"], "run end time")
    engine_error = _require_bool(record["engine_error"], "engine_error")
    interrupted = _require_bool(record["interrupted"], "interrupted")
    diagnostics = record["diagnostics"]
    if (
        type(diagnostics) is not list
        or len(diagnostics) > 10_000
        or any(type(item) is not str or not item or len(item) > 4096 for item in diagnostics)
        or (engine_error and not diagnostics)
        or (interrupted and not engine_error)
    ):
        raise ReportError("invalid run diagnostics or execution flags")
    aggregate_budget = _require_int(
        record["output_budget_bytes"], "output_budget_bytes", 1, MAX_TOTAL_OUTPUT_BYTES
    )

    # Validate every manifest hash/size with bounded reads, then provide stream
    # bytes to the assertion recomputation below.
    output_paths: dict[str, bytes] = {}
    manifest_total = 0
    for name, (declared_size, declared_digest) in manifest_data.items():
        if name == "contract.json":
            maximum = MAX_CONTRACT_BYTES
        elif name == "run.json":
            maximum = MAX_METADATA_BYTES
        elif name.startswith("checks/"):
            maximum = MAX_STREAM_BYTES
        else:
            raise ReportError(f"unexpected manifest artifact {name!r}")
        content = _read_regular(run_path / name, maximum, name)
        if len(content) != declared_size or hashlib.sha256(content).hexdigest() != declared_digest:
            raise ReportError(f"artifact integrity mismatch for {name!r}")
        manifest_total += len(content)
        if name.startswith("checks/"):
            output_paths[name] = content
    if manifest_total > MAX_CONTRACT_BYTES + MAX_METADATA_BYTES + MAX_TOTAL_OUTPUT_BYTES:
        raise ReportError("evidence exceeds total bounded size")

    check_records = record["checks"]
    if type(check_records) is not list or len(check_records) != len(contract.checks):
        raise ReportError("check records do not match contract")
    check_outcomes: dict[str, str] = {}
    expected_artifacts = {"contract.json", "run.json"}
    expected_directories: set[str] = set()
    output_size = [0]
    check_results_for_render: list[dict[str, Any]] = []
    for check, check_record in zip(contract.checks, check_records, strict=True):
        item = _require_object(check_record, {"id", "outcome", "execution", "assertions"}, f"check {check.id}")
        if item["id"] != check.id:
            raise ReportError("check record order/ID disagrees with contract")
        outcome = _require_string(item["outcome"], f"check {check.id} outcome", max_length=16)
        if outcome not in {"PASS", "FAIL", "ERROR", "NOT_RUN"}:
            raise ReportError(f"check {check.id}: unsupported outcome")
        execution_data = item["execution"]
        assertion_data = item["assertions"]
        if execution_data is None:
            if outcome != "NOT_RUN" or assertion_data != []:
                raise ReportError(f"check {check.id}: invalid unstarted-check record")
            check_outcomes[check.id] = "NOT_RUN"
            check_results_for_render.append(item)
            continue
        expected_stdout = f"checks/{check.id}/stdout.log"
        expected_stderr = f"checks/{check.id}/stderr.log"
        if expected_stdout not in output_paths or expected_stderr not in output_paths:
            raise ReportError(f"check {check.id}: required stream artifact is missing")
        expected_artifacts.update({expected_stdout, expected_stderr})
        expected_directories.update({"checks", f"checks/{check.id}"})
        if not isinstance(execution_data, dict):
            raise ReportError(f"check {check.id}: execution metadata must be an object")
        result, recomputed_assertions, regex_error = _validate_execution(
            execution_data,
            check,
            resolved_root,
            aggregate_budget,
            interrupted and "assertion_evaluation_interrupted" in diagnostics,
            output_paths,
            output_size,
        )
        if not _assertions_match(
            assertion_data,
            recomputed_assertions,
            allowed_regex_errors={
                diagnostic
                for entry in diagnostics
                if entry.startswith(f"assertion_error:{check.id}:")
                for diagnostic in (entry[len(f"assertion_error:{check.id}:"):],)
                if engine_error
            },
        ):
            raise ReportError(f"check {check.id}: stored assertion results are inconsistent")
        has_error = result.error_reason is not None or regex_error is not None or any(
            assertion["outcome"] == "ERROR" for assertion in assertion_data
        )
        has_failure = any(assertion["outcome"] == "FAIL" for assertion in assertion_data)
        derived = "ERROR" if has_error else ("FAIL" if has_failure else "PASS")
        if outcome != derived:
            raise ReportError(f"check {check.id}: stored outcome is inconsistent")
        check_outcomes[check.id] = derived
        check_results_for_render.append(item)
    if expected_artifacts != files - {"manifest.json"}:
        raise ReportError("run artifacts do not match started checks")
    if directories != expected_directories:
        raise ReportError("run directory layout contains unexpected or missing directories")

    raw_output_bytes = _require_int(record["raw_output_bytes"], "raw_output_bytes", 0, MAX_TOTAL_OUTPUT_BYTES)
    if raw_output_bytes != output_size[0]:
        raise ReportError("raw output byte count is inconsistent")
    aggregate = aggregate_results(
        contract,
        check_outcomes,
        force_error=engine_error or interrupted,
        diagnostics=tuple(diagnostics),
    )
    requirements = record["requirements"]
    if type(requirements) is not list or len(requirements) != len(contract.requirements):
        raise ReportError("requirement records do not match contract")
    expected_requirements = [
        {"id": requirement.id, "outcome": aggregate.requirement_outcomes[requirement.id]}
        for requirement in contract.requirements
    ]
    if requirements != expected_requirements:
        raise ReportError("stored requirement outcomes are inconsistent")
    stored_overall = _require_string(record["outcome"], "overall outcome", max_length=16)
    if stored_overall != aggregate.overall_outcome:
        raise ReportError("stored overall outcome is inconsistent")

    return record, contract, run_path


__all__ = [
    "MAX_METADATA_BYTES",
    "MAX_STREAM_BYTES",
    "MAX_TOTAL_OUTPUT_BYTES",
    "ReportError",
    "load_historical_run",
]
