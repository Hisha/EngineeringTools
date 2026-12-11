from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from engtools.contract import ContractReadError, load_contract
from engtools.paths import (
    PathValidationError,
    resolve_cwd,
    validate_evidence_root,
    validate_relative_cwd,
    validate_root,
)


class PathTests(unittest.TestCase):
    def test_missing_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            missing = Path(temporary) / "missing"
            with self.assertRaises(PathValidationError):
                validate_root(missing)

    def test_non_directory_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            file_path = Path(temporary) / "file"
            file_path.write_text("x", encoding="utf-8")
            with self.assertRaises(PathValidationError):
                validate_root(file_path)

    def test_missing_cwd_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(PathValidationError):
                resolve_cwd(temporary, "missing")

    def test_non_directory_cwd_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            (Path(temporary) / "file").write_text("x", encoding="utf-8")
            with self.assertRaises(PathValidationError):
                resolve_cwd(temporary, "file")

    def test_exact_dot_is_root_and_internal_dot_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(resolve_cwd(temporary, "."), Path(temporary).resolve())
        with self.assertRaises(PathValidationError):
            validate_relative_cwd("a/./b")

    def test_absolute_cwd_is_rejected(self) -> None:
        with self.assertRaises(PathValidationError):
            validate_relative_cwd("/tmp")

    def test_parent_traversal_is_rejected(self) -> None:
        for value in ("..", "../outside", "a/../b"):
            with self.subTest(value=value), self.assertRaises(PathValidationError):
                validate_relative_cwd(value)

    def test_empty_path_components_are_rejected(self) -> None:
        for value in ("a//b", "a/", "//"):
            with self.subTest(value=value), self.assertRaises(PathValidationError):
                validate_relative_cwd(value)

    def test_control_characters_are_rejected(self) -> None:
        for value in ("a\nb", "a\x00b", "a\x85b"):
            with self.subTest(value=value), self.assertRaises(PathValidationError):
                validate_relative_cwd(value)

    def test_symlink_to_inside_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "actual").mkdir()
            (root / "link").symlink_to(root / "actual", target_is_directory=True)
            with self.assertRaises(PathValidationError) as caught:
                resolve_cwd(root, "link")
            self.assertIn("symlink", str(caught.exception))

    def test_symlink_to_outside_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary, tempfile.TemporaryDirectory() as outside:
            root = Path(temporary)
            (root / "link").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(PathValidationError) as caught:
                resolve_cwd(root, "link")
            self.assertIn("symlink", str(caught.exception))

    def test_evidence_root_inside_target_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            evidence = root / "evidence"
            evidence.mkdir()
            with self.assertRaises(PathValidationError):
                validate_evidence_root(evidence, root)

    def test_target_inside_evidence_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            evidence = Path(temporary)
            target = evidence / "target"
            target.mkdir()
            with self.assertRaises(PathValidationError):
                validate_evidence_root(evidence, target)

    def test_evidence_root_final_symlink_is_rejected_with_trailing_slash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "target"
            root.mkdir()
            evidence_target = base / "evidence-target"
            evidence_target.mkdir()
            evidence_link = base / "evidence-link"
            evidence_link.symlink_to(evidence_target, target_is_directory=True)

            for spelling in (str(evidence_link), str(evidence_link) + "/"):
                with self.subTest(spelling=spelling), self.assertRaises(PathValidationError):
                    validate_evidence_root(spelling, root)

    def test_missing_evidence_root_is_rejected_without_creation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "root"
            root.mkdir()
            missing = Path(temporary) / "evidence"
            with self.assertRaises(PathValidationError):
                validate_evidence_root(missing, root)
            self.assertFalse(missing.exists())

    def test_contract_symlink_is_rejected(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "valid-contract.json"
        with tempfile.TemporaryDirectory() as temporary:
            link = Path(temporary) / "contract.json"
            link.symlink_to(fixture)
            with self.assertRaises(ContractReadError):
                load_contract(link)

    def test_nonregular_contract_directory_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ContractReadError):
                load_contract(temporary)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO requires POSIX")
    def test_fifo_contract_is_rejected_without_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fifo = Path(temporary) / "contract.fifo"
            os.mkfifo(fifo)
            with self.assertRaises(ContractReadError):
                load_contract(fifo)


if __name__ == "__main__":
    unittest.main()
