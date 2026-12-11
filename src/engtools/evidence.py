"""Private staging and atomic publication of versioned verification evidence."""

from __future__ import annotations

import ctypes
import errno
import hashlib
import json
import os
import re
import secrets
import stat
import uuid
from pathlib import Path
from typing import Any, Callable

EVIDENCE_VERSION = 1
RUN_ID_PATTERN = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",
    re.ASCII,
)
_ARTIFACT_PATTERN = re.compile(
    r"(?:contract\.json|run\.json|checks/[A-Z][A-Z0-9_-]{0,63}/(?:stdout|stderr)\.log)",
    re.ASCII,
)


class EvidenceError(OSError):
    """Controlled evidence creation, integrity, or publication failure."""


def valid_run_id(value: str) -> bool:
    if type(value) is not str or RUN_ID_PATTERN.fullmatch(value) is None:
        return False
    try:
        parsed = uuid.UUID(value)
    except ValueError:
        return False
    return parsed.version == 4 and str(parsed) == value


def _json_bytes(value: Any) -> bytes:
    try:
        return (json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise EvidenceError("cannot serialize evidence metadata") from exc


def _write_private_file(path: Path, content: bytes) -> None:
    descriptor: int | None = None
    try:
        descriptor = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
        os.fchmod(descriptor, 0o600)
        view = memoryview(content)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise OSError("short evidence write")
            view = view[written:]
        os.fsync(descriptor)
    except OSError as exc:
        raise EvidenceError(f"cannot write evidence file ({exc.__class__.__name__})") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _rename_noreplace(source: Path, destination: Path) -> None:
    """Linux atomic same-filesystem directory rename that refuses replacement."""
    libc = ctypes.CDLL(None, use_errno=True)
    renameat2 = getattr(libc, "renameat2", None)
    if renameat2 is None:
        raise EvidenceError("atomic no-replace directory publication is unavailable")
    renameat2.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    renameat2.restype = ctypes.c_int
    result = renameat2(
        -100,
        os.fsencode(source),
        -100,
        os.fsencode(destination),
        1,  # RENAME_NOREPLACE
    )
    if result != 0:
        error = ctypes.get_errno()
        raise EvidenceError(f"cannot publish evidence directory ({os.strerror(error)})")


def publish_run(
    evidence_root: str | os.PathLike[str],
    run_record: dict[str, Any],
    contract_bytes: bytes,
    stream_artifacts: dict[str, bytes],
    *,
    before_publish: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[str, Path]:
    """Write all artifacts privately, then atomically publish a unique run."""
    try:
        root = Path(evidence_root)
        root_metadata = root.lstat()
    except (OSError, TypeError, ValueError) as exc:
        raise EvidenceError("evidence root cannot be inspected") from exc
    if stat.S_ISLNK(root_metadata.st_mode) or not stat.S_ISDIR(root_metadata.st_mode):
        raise EvidenceError("evidence root must be a non-symlink directory")

    run_id = str(uuid.uuid4())
    final_path = root / run_id
    staging_path = root / f".staging-{run_id}-{secrets.token_hex(8)}"
    record = dict(run_record)
    record["evidence_version"] = EVIDENCE_VERSION
    record["run_id"] = run_id
    if not valid_run_id(run_id):
        raise EvidenceError("generated unsafe run identifier")

    artifacts: dict[str, bytes] = {"contract.json": contract_bytes}
    for relative_name, content in stream_artifacts.items():
        if (
            type(relative_name) is not str
            or _ARTIFACT_PATTERN.fullmatch(relative_name) is None
            or relative_name in artifacts
            or type(content) is not bytes
        ):
            raise EvidenceError("invalid stream artifact name or content")
        artifacts[relative_name] = content

    try:
        os.mkdir(staging_path, 0o700)
        os.chmod(staging_path, 0o700)
        for relative_name, content in artifacts.items():
            path = staging_path / relative_name
            if relative_name.startswith("checks/"):
                checks_directory = staging_path / "checks"
                if not checks_directory.exists():
                    os.mkdir(checks_directory, 0o700)
                    os.chmod(checks_directory, 0o700)
                check_directory = path.parent
                if not check_directory.exists():
                    os.mkdir(check_directory, 0o700)
                    os.chmod(check_directory, 0o700)
            _write_private_file(path, content)
        if before_publish is not None:
            before_publish(record)
        artifacts["run.json"] = _json_bytes(record)
        _write_private_file(staging_path / "run.json", artifacts["run.json"])
        manifest_entries = [
            {
                "path": name,
                "size": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            for name, content in sorted(artifacts.items())
        ]
        manifest_bytes = _json_bytes({"artifacts": manifest_entries})
        _write_private_file(staging_path / "manifest.json", manifest_bytes)
        stage_directories = sorted(
            (path for path in staging_path.rglob("*") if path.is_dir()),
            key=lambda path: len(path.parts),
            reverse=True,
        )
        for directory in [*stage_directories, staging_path]:
            directory_descriptor = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_descriptor)
            finally:
                os.close(directory_descriptor)
        if final_path.exists():
            raise EvidenceError("run identifier collision")
        _rename_noreplace(staging_path, final_path)
        return run_id, final_path
    except EvidenceError:
        raise
    except OSError as exc:
        raise EvidenceError(f"evidence publication failed ({exc.__class__.__name__})") from exc


__all__ = [
    "EVIDENCE_VERSION",
    "EvidenceError",
    "RUN_ID_PATTERN",
    "publish_run",
    "valid_run_id",
]
