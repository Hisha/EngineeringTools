"""Target root, check cwd, and evidence-root validation."""

from __future__ import annotations

import os
import stat
import unicodedata
from pathlib import Path
from typing import TypeAlias

PathLike: TypeAlias = str | os.PathLike[str]


class PathValidationError(ValueError):
    """A controlled path validation failure."""


def _resolve_existing_directory(value: PathLike, label: str) -> Path:
    try:
        resolved = Path(value).resolve(strict=True)
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise PathValidationError(f"{label}: directory does not exist or cannot be resolved") from exc
    try:
        mode = resolved.stat().st_mode
    except OSError as exc:
        raise PathValidationError(f"{label}: cannot inspect directory") from exc
    if not stat.S_ISDIR(mode):
        raise PathValidationError(f"{label}: not a directory")
    return resolved


def validate_root(root: PathLike) -> Path:
    """Resolve and validate an existing target root directory."""
    return _resolve_existing_directory(root, "root")


def validate_relative_cwd(cwd: str) -> tuple[str, ...]:
    """Validate POSIX-relative cwd syntax, without accessing the filesystem.

    Only the entire value ``.`` denotes the root. Empty, parent, absolute, or
    embedded-dot components are rejected rather than normalized.
    """
    if type(cwd) is not str:
        raise PathValidationError("cwd: expected string")
    if not cwd:
        raise PathValidationError("cwd: must not be empty")
    if len(cwd) > 4096:
        raise PathValidationError("cwd: exceeds 4096 characters")
    if any(unicodedata.category(char) == "Cc" for char in cwd):
        raise PathValidationError("cwd: control characters are forbidden")
    if cwd.startswith("/"):
        raise PathValidationError("cwd: absolute paths are forbidden")
    if cwd == ".":
        return ()

    components = tuple(cwd.split("/"))
    if any(component == "" for component in components):
        raise PathValidationError("cwd: empty path components are forbidden")
    if any(component == ".." for component in components):
        raise PathValidationError("cwd: parent traversal is forbidden")
    if any(component == "." for component in components):
        raise PathValidationError("cwd: embedded '.' components are forbidden")
    return components


def resolve_cwd(root: PathLike, cwd: str) -> Path:
    """Resolve an existing cwd under root and reject symlink components.

    Call immediately before process launch as well as during preflight. This
    narrows, but cannot eliminate, same-account filesystem races.
    """
    canonical_root = validate_root(root)
    components = validate_relative_cwd(cwd)
    if not components:
        return canonical_root

    current = canonical_root
    for index, component in enumerate(components):
        current = current / component
        try:
            metadata = current.lstat()
        except OSError as exc:
            raise PathValidationError(f"cwd: component {component!r} does not exist or cannot be inspected") from exc
        if stat.S_ISLNK(metadata.st_mode):
            raise PathValidationError(f"cwd: symlink component {component!r} is forbidden")
        if index < len(components) - 1 and not stat.S_ISDIR(metadata.st_mode):
            raise PathValidationError(f"cwd: component {component!r} is not a directory")

    try:
        resolved = current.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise PathValidationError("cwd: cannot resolve directory") from exc
    if not resolved.is_dir():
        raise PathValidationError("cwd: not a directory")
    try:
        resolved.relative_to(canonical_root)
    except ValueError as exc:
        raise PathValidationError("cwd: resolved path escapes root") from exc
    return resolved


def validate_evidence_root(evidence_root: PathLike, root: PathLike) -> Path:
    """Validate an existing evidence directory and reject overlap either way."""
    canonical_root = validate_root(root)
    try:
        supplied_path = os.fsdecode(os.fspath(evidence_root))
        final_component = Path(os.path.normpath(supplied_path))
        final_metadata = final_component.lstat()
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise PathValidationError("evidence root: cannot inspect final path component") from exc
    if stat.S_ISLNK(final_metadata.st_mode):
        raise PathValidationError("evidence root: final path component must not be a symlink")
    canonical_evidence = _resolve_existing_directory(evidence_root, "evidence root")
    if (
        canonical_evidence == canonical_root
        or canonical_evidence.is_relative_to(canonical_root)
        or canonical_root.is_relative_to(canonical_evidence)
    ):
        raise PathValidationError("evidence root: must not overlap target root")
    return canonical_evidence
