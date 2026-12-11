"""Strict, bounded loader for version 1 verification contracts."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import (
    Check,
    Contract,
    Mapping,
    OutputAssertions,
    Requirement,
    StreamAssertions,
)
from .paths import PathValidationError, validate_relative_cwd

MAX_CONTRACT_BYTES = 4 * 1024 * 1024
MAX_REQUIREMENTS = 10_000
MAX_CHECKS = 10_000
MAX_MAPPINGS = 100_000
MAX_ASSERTIONS_PER_KIND = 100
MAX_ARGV_COUNT = 128
DEFAULT_OUTPUT_LIMIT_BYTES = 4 * 1024 * 1024
MAX_OUTPUT_LIMIT_BYTES = 64 * 1024 * 1024
MAX_NESTING_DEPTH = 32
_ID_PATTERN = re.compile(r"[A-Z][A-Z0-9_-]{0,63}", re.ASCII)
_EXPECTED_DIGEST_PATTERN = re.compile(r"[0-9A-Fa-f]{64}", re.ASCII)


class ContractError(ValueError):
    """Controlled contract input or validation failure."""

    def __init__(self, message: str, *, category: str = "invalid_contract") -> None:
        super().__init__(message)
        self.category = category


class ContractReadError(ContractError):
    """The contract could not be opened/read as a regular bounded file."""


class ContractChangedError(ContractError):
    """A previously loaded contract no longer matches its raw-byte snapshot."""


@dataclass(frozen=True)
class ContractLimits:
    """Resource limits; injectable for focused resource-boundary tests."""

    max_contract_bytes: int = MAX_CONTRACT_BYTES
    max_mappings: int = MAX_MAPPINGS
    max_nesting_depth: int = MAX_NESTING_DEPTH


class _DuplicateKey(ValueError):
    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def _validate_expected_digest(value: str | None) -> str | None:
    if value is None:
        return None
    if type(value) is not str or _EXPECTED_DIGEST_PATTERN.fullmatch(value) is None:
        raise ContractError(
            "expected_sha256: must be exactly 64 ASCII hexadecimal characters",
            category="invalid_digest",
        )
    return value.lower()


def read_contract_bytes(
    path: str | os.PathLike[str], *, max_bytes: int = MAX_CONTRACT_BYTES
) -> tuple[bytes, Path]:
    """Read one bounded snapshot from a regular, non-symlink final path.

    O_NONBLOCK avoids hanging on FIFOs; O_NOFOLLOW closes the final-component
    symlink race on Linux. The opened descriptor is checked before reading.
    """
    try:
        contract_path = Path(path).absolute()
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NONBLOCK", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(contract_path, flags)
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise ContractReadError(
            f"contract: cannot open regular file ({exc.__class__.__name__})",
            category="contract_io",
        ) from exc

    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ContractReadError("contract: path is not a regular file", category="contract_io")
        chunks: list[bytes] = []
        total = 0
        while total <= max_bytes:
            request_size = min(65536, max_bytes + 1 - total)
            if request_size <= 0:
                break
            try:
                chunk = os.read(descriptor, request_size)
            except OSError as exc:
                raise ContractReadError(
                    f"contract: read failed ({exc.__class__.__name__})",
                    category="contract_io",
                ) from exc
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        raw = b"".join(chunks)
    finally:
        os.close(descriptor)

    if len(raw) > max_bytes:
        raise ContractError(
            f"contract: exceeds {max_bytes} byte limit",
            category="contract_too_large",
        )
    return raw, contract_path


def _check_json_nesting(text: str, maximum: int) -> None:
    depth = 0
    in_string = False
    escaped = False
    for character in text:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > maximum:
                raise ContractError(
                    f"contract: nesting exceeds {maximum} levels",
                    category="excessive_nesting",
                )
        elif character in "]}":
            depth -= 1


def _reject_constant(value: str) -> Any:
    raise ContractError(f"contract: non-finite numeric constant {value}", category="invalid_number")


def _parse_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ContractError("contract: numeric literal overflows to a non-finite value", category="invalid_number")
    return result


def _parse_int(value: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise ContractError("contract: integer literal exceeds parser limits", category="invalid_number") from exc


def _object_from_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKey(key)
        result[key] = value
    return result


def _reject_surrogates(value: Any, path: str = "contract") -> None:
    if type(value) is str:
        if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
            raise ContractError(f"{path}: lone Unicode surrogate is forbidden", category="invalid_unicode")
    elif type(value) is list:
        for index, item in enumerate(value):
            _reject_surrogates(item, f"{path}[{index}]")
    elif type(value) is dict:
        for key, item in value.items():
            _reject_surrogates(key, f"{path}.<key>")
            _reject_surrogates(item, f"{path}.{key}")


def _object(value: Any, required: set[str], optional: set[str], path: str) -> dict[str, Any]:
    if type(value) is not dict:
        raise ContractError(f"{path}: expected object", category="wrong_type")
    keys = set(value)
    unknown = keys - required - optional
    missing = required - keys
    if unknown:
        key = sorted(unknown)[0]
        raise ContractError(f"{path}.{key}: unknown field", category="unknown_field")
    if missing:
        key = sorted(missing)[0]
        raise ContractError(f"{path}.{key}: required field is missing", category="missing_field")
    return value


def _array(value: Any, path: str, minimum: int, maximum: int) -> list[Any]:
    if type(value) is not list:
        raise ContractError(f"{path}: expected array", category="wrong_type")
    if not minimum <= len(value) <= maximum:
        raise ContractError(
            f"{path}: expected {minimum}..{maximum} entries, got {len(value)}",
            category="array_bounds",
        )
    return value


def _string(value: Any, path: str, maximum: int, *, nonempty: bool = True) -> str:
    if type(value) is not str:
        raise ContractError(f"{path}: expected string", category="wrong_type")
    if nonempty and not value:
        raise ContractError(f"{path}: must not be empty", category="empty_string")
    if len(value) > maximum:
        raise ContractError(f"{path}: exceeds {maximum} characters", category="string_bounds")
    return value


def _identifier(value: Any, path: str) -> str:
    identifier = _string(value, path, 64)
    if _ID_PATTERN.fullmatch(identifier) is None:
        raise ContractError(
            f"{path}: expected full-token ASCII identifier [A-Z][A-Z0-9_-]{{0,63}}",
            category="invalid_identifier",
        )
    return identifier


def _unique(values: list[str], path: str) -> None:
    seen: set[str] = set()
    for index, value in enumerate(values):
        if value in seen:
            raise ContractError(f"{path}[{index}]: duplicate value {value!r}", category="duplicate_id")
        seen.add(value)


def _assertion_array(
    value: Any, path: str, *, pattern: bool = False
) -> tuple[str, ...]:
    values = _array(value, path, 0, MAX_ASSERTIONS_PER_KIND)
    result: list[str] = []
    seen: set[str] = set()
    max_length = 1024 if pattern else 4096
    for index, item in enumerate(values):
        text = _string(item, f"{path}[{index}]", max_length)
        if text in seen:
            raise ContractError(f"{path}[{index}]: duplicate assertion", category="duplicate_assertion")
        seen.add(text)
        result.append(text)
    return tuple(result)


def _compile_patterns(patterns: tuple[str, ...], path: str) -> tuple[re.Pattern[str], ...]:
    compiled: list[re.Pattern[str]] = []
    for index, pattern in enumerate(patterns):
        try:
            compiled.append(re.compile(pattern))
        except (re.error, RecursionError, OverflowError) as exc:
            raise ContractError(
                f"{path}[{index}]: invalid regular expression",
                category="invalid_regex",
            ) from exc
    return tuple(compiled)


def _stream_assertions(value: Any, path: str) -> StreamAssertions:
    fields = {"contains", "not_contains", "regex", "not_regex"}
    obj = _object(value, fields, set(), path)
    contains = _assertion_array(obj["contains"], f"{path}.contains")
    not_contains = _assertion_array(obj["not_contains"], f"{path}.not_contains")
    regex = _assertion_array(obj["regex"], f"{path}.regex", pattern=True)
    not_regex = _assertion_array(obj["not_regex"], f"{path}.not_regex", pattern=True)

    if set(contains) & set(not_contains):
        raise ContractError(f"{path}: identical required/forbidden literal", category="contradictory_assertions")
    for required in contains:
        if any(forbidden in required for forbidden in not_contains):
            raise ContractError(
                f"{path}: required literal contains a forbidden literal",
                category="contradictory_assertions",
            )
    if set(regex) & set(not_regex):
        raise ContractError(f"{path}: identical required/forbidden regex", category="contradictory_assertions")

    compiled_regex = _compile_patterns(regex, f"{path}.regex")
    compiled_not_regex = _compile_patterns(not_regex, f"{path}.not_regex")
    return StreamAssertions(
        contains=contains,
        not_contains=not_contains,
        regex=regex,
        not_regex=not_regex,
        compiled_regex=compiled_regex,
        compiled_not_regex=compiled_not_regex,
    )


def _build_contract(
    document: Any,
    raw: bytes,
    source_path: Path | None,
    expected_digest: str | None,
    limits: ContractLimits,
) -> Contract:
    root = _object(
        document,
        {"schema_version", "assignment_id", "assignment_version", "title", "requirements", "checks", "mappings"},
        set(),
        "contract",
    )
    schema_version = _string(root["schema_version"], "schema_version", 16)
    if schema_version != "1.0":
        raise ContractError("schema_version: unsupported version", category="unsupported_version")
    assignment_id = _identifier(root["assignment_id"], "assignment_id")
    assignment_version = _string(root["assignment_version"], "assignment_version", 64)
    title = _string(root["title"], "title", 200)

    requirement_values = _array(root["requirements"], "requirements", 1, MAX_REQUIREMENTS)
    requirements: list[Requirement] = []
    for index, value in enumerate(requirement_values):
        path = f"requirements[{index}]"
        obj = _object(value, {"id", "description"}, set(), path)
        requirements.append(
            Requirement(
                id=_identifier(obj["id"], f"{path}.id"),
                description=_string(obj["description"], f"{path}.description", 2000),
            )
        )
    _unique([item.id for item in requirements], "requirements")

    check_values = _array(root["checks"], "checks", 1, MAX_CHECKS)
    checks: list[Check] = []
    check_fields = {
        "id", "description", "argv", "cwd", "timeout_seconds",
        "expected_exit_code", "assertions",
    }
    for index, value in enumerate(check_values):
        path = f"checks[{index}]"
        obj = _object(value, check_fields, {"output_limit_bytes"}, path)
        check_id = _identifier(obj["id"], f"{path}.id")
        description = _string(obj["description"], f"{path}.description", 2000)

        argv_values = _array(obj["argv"], f"{path}.argv", 1, MAX_ARGV_COUNT)
        argv: list[str] = []
        encoded_size = 0
        for argument_index, argument in enumerate(argv_values):
            argument = _string(
                argument,
                f"{path}.argv[{argument_index}]",
                4096,
                nonempty=(argument_index == 0),
            )
            if "\x00" in argument:
                raise ContractError(f"{path}.argv[{argument_index}]: NUL is forbidden", category="invalid_argv")
            try:
                encoded_size += len(argument.encode("utf-8", errors="strict"))
            except UnicodeEncodeError as exc:
                raise ContractError(
                    f"{path}.argv[{argument_index}]: invalid Unicode",
                    category="invalid_unicode",
                ) from exc
            argv.append(argument)
        if encoded_size > 65_536:
            raise ContractError(f"{path}.argv: exceeds 65536 UTF-8 bytes", category="argv_bounds")

        cwd = _string(obj["cwd"], f"{path}.cwd", 4096)
        try:
            validate_relative_cwd(cwd)
        except PathValidationError as exc:
            raise ContractError(f"{path}.{exc}", category="invalid_cwd") from exc

        timeout = obj["timeout_seconds"]
        if type(timeout) not in (int, float):
            raise ContractError(f"{path}.timeout_seconds: expected number, not bool", category="wrong_type")
        if type(timeout) is float and not math.isfinite(timeout):
            raise ContractError(f"{path}.timeout_seconds: must be finite", category="invalid_number")
        if not 0.1 <= timeout <= 3600:
            raise ContractError(f"{path}.timeout_seconds: outside 0.1..3600", category="numeric_bounds")
        timeout_value = float(timeout)

        exit_code = obj["expected_exit_code"]
        if type(exit_code) is not int:
            raise ContractError(f"{path}.expected_exit_code: expected integer, not bool", category="wrong_type")
        if not 0 <= exit_code <= 255:
            raise ContractError(f"{path}.expected_exit_code: outside 0..255", category="numeric_bounds")

        assertion_obj = _object(obj["assertions"], {"stdout", "stderr"}, set(), f"{path}.assertions")
        assertions = OutputAssertions(
            stdout=_stream_assertions(assertion_obj["stdout"], f"{path}.assertions.stdout"),
            stderr=_stream_assertions(assertion_obj["stderr"], f"{path}.assertions.stderr"),
        )

        output_limit = obj.get("output_limit_bytes")
        if "output_limit_bytes" in obj:
            if type(output_limit) is not int:
                raise ContractError(
                    f"{path}.output_limit_bytes: expected integer, not bool",
                    category="wrong_type",
                )
            if not 1 <= output_limit <= MAX_OUTPUT_LIMIT_BYTES:
                raise ContractError(
                    f"{path}.output_limit_bytes: outside 1..{MAX_OUTPUT_LIMIT_BYTES}",
                    category="numeric_bounds",
                )

        checks.append(
            Check(
                id=check_id,
                description=description,
                argv=tuple(argv),
                cwd=cwd,
                timeout_seconds=timeout_value,
                expected_exit_code=exit_code,
                assertions=assertions,
                output_limit_bytes=output_limit,
            )
        )
    _unique([item.id for item in checks], "checks")

    mapping_values = _array(root["mappings"], "mappings", 1, limits.max_mappings)
    mappings: list[Mapping] = []
    mapping_pairs: set[tuple[str, str]] = set()
    known_requirements = {item.id for item in requirements}
    known_checks = {item.id for item in checks}
    covered_requirements: set[str] = set()
    covered_checks: set[str] = set()
    for index, value in enumerate(mapping_values):
        path = f"mappings[{index}]"
        obj = _object(value, {"requirement_id", "check_id"}, set(), path)
        requirement_id = _string(obj["requirement_id"], f"{path}.requirement_id", 64)
        check_id = _string(obj["check_id"], f"{path}.check_id", 64)
        if requirement_id not in known_requirements:
            raise ContractError(f"{path}.requirement_id: unknown reference", category="dangling_reference")
        if check_id not in known_checks:
            raise ContractError(f"{path}.check_id: unknown reference", category="dangling_reference")
        pair = requirement_id, check_id
        if pair in mapping_pairs:
            raise ContractError(f"{path}: duplicate mapping pair", category="duplicate_mapping")
        mapping_pairs.add(pair)
        covered_requirements.add(requirement_id)
        covered_checks.add(check_id)
        mappings.append(Mapping(requirement_id, check_id))

    orphan_checks = known_checks - covered_checks
    if orphan_checks:
        raise ContractError(f"checks: unmapped check {sorted(orphan_checks)[0]!r}", category="orphan_check")
    uncovered = known_requirements - covered_requirements
    if uncovered:
        raise ContractError(
            f"requirements: uncovered requirement {sorted(uncovered)[0]!r}",
            category="uncovered_requirement",
        )

    digest = hashlib.sha256(raw).hexdigest()
    if expected_digest is not None and not hmac.compare_digest(digest, expected_digest):
        raise ContractError("expected_sha256: digest does not match raw contract bytes", category="digest_mismatch")
    return Contract(
        schema_version=schema_version,
        assignment_id=assignment_id,
        assignment_version=assignment_version,
        title=title,
        requirements=tuple(requirements),
        checks=tuple(checks),
        mappings=tuple(mappings),
        raw_bytes=raw,
        sha256=digest,
        source_path=source_path,
        expected_sha256=expected_digest,
    )


def parse_contract(
    raw: bytes,
    *,
    expected_sha256: str | None = None,
    source_path: Path | None = None,
    limits: ContractLimits = ContractLimits(),
) -> Contract:
    """Parse and validate raw contract bytes without launching a process."""
    expected_digest = _validate_expected_digest(expected_sha256)
    if type(raw) is not bytes:
        raise ContractError("contract: expected raw bytes", category="wrong_type")
    if len(raw) > limits.max_contract_bytes:
        raise ContractError(
            f"contract: exceeds {limits.max_contract_bytes} byte limit",
            category="contract_too_large",
        )
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ContractError("contract: invalid UTF-8", category="invalid_utf8") from exc
    _check_json_nesting(text, limits.max_nesting_depth)
    try:
        document = json.loads(
            text,
            object_pairs_hook=_object_from_pairs,
            parse_constant=_reject_constant,
            parse_float=_parse_float,
            parse_int=_parse_int,
        )
    except _DuplicateKey as exc:
        raise ContractError(f"contract: duplicate object key {exc.key!r}", category="duplicate_key") from exc
    except ContractError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ContractError("contract: malformed JSON", category="malformed_json") from exc
    _reject_surrogates(document)
    return _build_contract(document, raw, source_path, expected_digest, limits)


def load_contract(
    path: str | os.PathLike[str],
    *,
    expected_sha256: str | None = None,
    limits: ContractLimits = ContractLimits(),
) -> Contract:
    """Read one raw snapshot and validate the complete contract."""
    expected_digest = _validate_expected_digest(expected_sha256)
    raw, source_path = read_contract_bytes(path, max_bytes=limits.max_contract_bytes)
    return parse_contract(
        raw,
        expected_sha256=expected_digest,
        source_path=source_path,
        limits=limits,
    )


def recheck_contract(contract: Contract) -> None:
    """Fail if the source path no longer contains the loaded raw snapshot."""
    if contract.source_path is None:
        raise ContractChangedError(
            "contract: no source path is available for recheck",
            category="contract_recheck_unavailable",
        )
    try:
        current, _ = read_contract_bytes(contract.source_path)
    except ContractError as exc:
        raise ContractChangedError(
            "contract: source cannot be re-read for integrity recheck",
            category="contract_changed",
        ) from exc
    if current != contract.raw_bytes or not hmac.compare_digest(
        hashlib.sha256(current).hexdigest(), contract.sha256
    ):
        raise ContractChangedError("contract: raw bytes changed after load", category="contract_changed")


__all__ = [
    "ContractChangedError",
    "ContractError",
    "ContractLimits",
    "ContractReadError",
    "DEFAULT_OUTPUT_LIMIT_BYTES",
    "MAX_CONTRACT_BYTES",
    "MAX_REQUIREMENTS",
    "MAX_CHECKS",
    "MAX_MAPPINGS",
    "MAX_ASSERTIONS_PER_KIND",
    "MAX_ARGV_COUNT",
    "MAX_OUTPUT_LIMIT_BYTES",
    "load_contract",
    "parse_contract",
    "read_contract_bytes",
    "recheck_contract",
]
