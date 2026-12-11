"""Immutable public data models for the v1 verification contract."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from re import Pattern


@dataclass(frozen=True)
class Requirement:
    id: str
    description: str


@dataclass(frozen=True)
class StreamAssertions:
    contains: tuple[str, ...] = ()
    not_contains: tuple[str, ...] = ()
    regex: tuple[str, ...] = ()
    not_regex: tuple[str, ...] = ()
    compiled_regex: tuple[Pattern[str], ...] = ()
    compiled_not_regex: tuple[Pattern[str], ...] = ()


@dataclass(frozen=True)
class OutputAssertions:
    stdout: StreamAssertions
    stderr: StreamAssertions


@dataclass(frozen=True)
class Check:
    id: str
    description: str
    argv: tuple[str, ...]
    cwd: str
    timeout_seconds: float
    expected_exit_code: int
    assertions: OutputAssertions
    output_limit_bytes: int | None = None


@dataclass(frozen=True)
class Mapping:
    requirement_id: str
    check_id: str


@dataclass(frozen=True)
class Contract:
    schema_version: str
    assignment_id: str
    assignment_version: str
    title: str
    requirements: tuple[Requirement, ...]
    checks: tuple[Check, ...]
    mappings: tuple[Mapping, ...]
    raw_bytes: bytes
    sha256: str
    source_path: Path | None = None
    expected_sha256: str | None = None
