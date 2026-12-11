from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import Any

from engtools.contract import (
    MAX_CONTRACT_BYTES,
    MAX_CHECKS,
    MAX_MAPPINGS,
    MAX_REQUIREMENTS,
    MAX_OUTPUT_LIMIT_BYTES,
    ContractChangedError,
    ContractError,
    ContractLimits,
    load_contract,
    parse_contract,
    recheck_contract,
)
ROOT = Path(__file__).resolve().parents[1]
VALID_FIXTURE = Path(__file__).parent / "fixtures" / "valid-contract.json"


def clone_document() -> dict[str, Any]:
    return json.loads(VALID_FIXTURE.read_text(encoding="utf-8"))


def encode_document(document: dict[str, Any]) -> bytes:
    return json.dumps(document, ensure_ascii=True, separators=(",", ":")).encode("utf-8")


def set_assertions(
    document: dict[str, Any],
    *,
    stdout: dict[str, list[str]] | None = None,
    stderr: dict[str, list[str]] | None = None,
) -> None:
    empty = {"contains": [], "not_contains": [], "regex": [], "not_regex": []}
    document["checks"][0]["assertions"] = {
        "stdout": json.loads(json.dumps(stdout if stdout is not None else empty)),
        "stderr": json.loads(json.dumps(stderr if stderr is not None else empty)),
    }


class ContractTests(unittest.TestCase):
    def assert_contract_error(self, raw: bytes, category: str, **kwargs: object) -> ContractError:
        with self.assertRaises(ContractError) as caught:
            parse_contract(raw, **kwargs)
        self.assertEqual(caught.exception.category, category)
        return caught.exception

    def test_valid_et000_illustrative_contract_and_shared_mappings(self) -> None:
        contract = load_contract(
            ROOT / "assignments" / "ET-000" / "verification-contract-draft.json"
        )
        self.assertEqual(contract.assignment_id, "DEMO-001")
        self.assertEqual(len(contract.requirements), 3)
        self.assertEqual(len(contract.checks), 2)
        self.assertEqual(len(contract.mappings), 4)
        self.assertEqual(
            [(item.requirement_id, item.check_id) for item in contract.mappings[-2:]],
            [("REQ-CLI", "CHECK-VALID"), ("REQ-CLI", "CHECK-REJECT")],
        )
        self.assertEqual(
            contract.sha256,
            hashlib.sha256(contract.raw_bytes).hexdigest(),
        )

    def test_minimal_fixture_accepts_empty_assertions(self) -> None:
        contract = load_contract(ROOT / "tests" / "fixtures" / "valid-contract.json")
        self.assertEqual(contract.checks[0].assertions.stdout.contains, ())
        self.assertEqual(contract.checks[0].assertions.stderr.not_regex, ())

    def test_returned_models_are_immutable(self) -> None:
        contract = load_contract(ROOT / "tests" / "fixtures" / "valid-contract.json")
        with self.assertRaises(FrozenInstanceError):
            contract.title = "mutated"
        with self.assertRaises(TypeError):
            contract.checks[0].argv[0] = "mutated"
        with self.assertRaises(FrozenInstanceError):
            contract.mappings[0].check_id = "mutated"

    def test_empty_nonzero_argv_argument_is_preserved(self) -> None:
        document = clone_document()
        document["checks"][0]["argv"].insert(1, "")
        contract = parse_contract(encode_document(document))
        self.assertEqual(contract.checks[0].argv[1], "")

    def test_regex_that_matches_empty_output_is_accepted(self) -> None:
        document = clone_document()
        set_assertions(document, stdout={"contains": [], "not_contains": [], "regex": ["a*"], "not_regex": []})
        contract = parse_contract(encode_document(document))
        self.assertIsNotNone(contract.checks[0].assertions.stdout.compiled_regex[0].search(""))

    def test_numeric_and_output_limit_inclusive_boundaries(self) -> None:
        document = clone_document()
        check = document["checks"][0]
        check["timeout_seconds"] = 0.1
        check["expected_exit_code"] = 0
        check["output_limit_bytes"] = 1
        lower = parse_contract(encode_document(document))
        self.assertEqual(lower.checks[0].timeout_seconds, 0.1)
        self.assertEqual(lower.checks[0].output_limit_bytes, 1)

        check["timeout_seconds"] = 3600
        check["expected_exit_code"] = 255
        check["output_limit_bytes"] = MAX_OUTPUT_LIMIT_BYTES
        upper = parse_contract(encode_document(document))
        self.assertEqual(upper.checks[0].timeout_seconds, 3600)
        self.assertEqual(upper.checks[0].expected_exit_code, 255)
        self.assertEqual(upper.checks[0].output_limit_bytes, MAX_OUTPUT_LIMIT_BYTES)

    def test_string_argv_and_assertion_size_boundaries(self) -> None:
        document = clone_document()
        document["assignment_version"] = "v" * 64
        document["title"] = "t" * 200
        document["requirements"][0]["description"] = "r" * 2000
        check = document["checks"][0]
        check["description"] = "c" * 2000
        check["argv"] = ["x" * 4096] * 16
        set_assertions(
            document,
            stdout={
                "contains": ["l" * 4096],
                "not_contains": [],
                "regex": ["a" * 1024],
                "not_regex": [],
            },
        )
        contract = parse_contract(encode_document(document))
        self.assertEqual(len(contract.checks[0].argv[0]), 4096)
        self.assertEqual(len(contract.checks[0].argv[0].encode("utf-8")) * 16, 65_536)
        self.assertEqual(len(contract.checks[0].assertions.stdout.contains[0]), 4096)
        self.assertEqual(len(contract.checks[0].assertions.stdout.regex[0]), 1024)

    def test_argv_count_and_assertion_array_count_boundaries(self) -> None:
        document = clone_document()
        document["checks"][0]["argv"] = ["x"] + [""] * 127
        patterns = [f"word{index}" for index in range(100)]
        set_assertions(
            document,
            stdout={"contains": patterns, "not_contains": [], "regex": [], "not_regex": []},
        )
        contract = parse_contract(encode_document(document))
        self.assertEqual(len(contract.checks[0].argv), 128)
        self.assertEqual(len(contract.checks[0].assertions.stdout.contains), 100)

    def test_production_resource_defaults_are_documented_values(self) -> None:
        self.assertEqual(MAX_CONTRACT_BYTES, 4 * 1024 * 1024)
        self.assertEqual(MAX_REQUIREMENTS, 10_000)
        self.assertEqual(MAX_CHECKS, 10_000)
        self.assertEqual(MAX_MAPPINGS, 100_000)
        from engtools.contract import DEFAULT_OUTPUT_LIMIT_BYTES

        self.assertEqual(DEFAULT_OUTPUT_LIMIT_BYTES, 4 * 1024 * 1024)

    def test_requirements_and_checks_exact_production_array_boundaries(self) -> None:
        requirements = [
            {"id": f"R{index:05d}", "description": "r"}
            for index in range(MAX_REQUIREMENTS)
        ]
        checks = [
            {
                "id": f"C{index:05d}",
                "description": "c",
                "argv": ["x"],
                "cwd": ".",
                "timeout_seconds": 1,
                "expected_exit_code": 0,
                "assertions": {
                    "stdout": {"contains": [], "not_contains": [], "regex": [], "not_regex": []},
                    "stderr": {"contains": [], "not_contains": [], "regex": [], "not_regex": []},
                },
            }
            for index in range(MAX_CHECKS)
        ]
        mappings = [
            {"requirement_id": f"R{index:05d}", "check_id": f"C{index:05d}"}
            for index in range(MAX_REQUIREMENTS)
        ]
        document = {
            "schema_version": "1.0",
            "assignment_id": "ET001",
            "assignment_version": "1",
            "title": "Maximum array fixture",
            "requirements": requirements,
            "checks": checks,
            "mappings": mappings,
        }
        contract = parse_contract(encode_document(document))
        self.assertEqual(len(contract.requirements), MAX_REQUIREMENTS)
        self.assertEqual(len(contract.checks), MAX_CHECKS)

        document["requirements"].append({"id": "R10000", "description": "overflow"})
        self.assert_contract_error(encode_document(document), "array_bounds")

        too_many_checks = clone_document()
        too_many_checks["checks"] = [
            {
                "id": f"C{index:05d}",
                "description": "c",
                "argv": ["x"],
                "cwd": ".",
                "timeout_seconds": 1,
                "expected_exit_code": 0,
                "assertions": {
                    "stdout": {"contains": [], "not_contains": [], "regex": [], "not_regex": []},
                    "stderr": {"contains": [], "not_contains": [], "regex": [], "not_regex": []},
                },
            }
            for index in range(MAX_CHECKS + 1)
        ]
        self.assert_contract_error(encode_document(too_many_checks), "array_bounds")

    def test_numeric_fields_reject_values_outside_inclusive_boundaries(self) -> None:
        invalid = (
            ("timeout_seconds", 0.099),
            ("timeout_seconds", 3600.001),
            ("expected_exit_code", -1),
            ("expected_exit_code", 256),
            ("output_limit_bytes", 0),
            ("output_limit_bytes", MAX_OUTPUT_LIMIT_BYTES + 1),
        )
        for field, value in invalid:
            document = clone_document()
            document["checks"][0][field] = value
            with self.subTest(field=field, value=value):
                self.assert_contract_error(encode_document(document), "numeric_bounds")

    def test_argv_empty_program_nul_oversize_and_count_overflow_are_rejected(self) -> None:
        mutations = []
        empty_program = clone_document()
        empty_program["checks"][0]["argv"][0] = ""
        mutations.append(empty_program)
        nul_argument = clone_document()
        nul_argument["checks"][0]["argv"].append("bad\x00arg")
        mutations.append(nul_argument)
        large_argument = clone_document()
        large_argument["checks"][0]["argv"][1:] = ["x" * 4097]
        mutations.append(large_argument)
        too_many = clone_document()
        too_many["checks"][0]["argv"] = ["x"] + [""] * 128
        mutations.append(too_many)
        over_encoded = clone_document()
        over_encoded["checks"][0]["argv"] = ["x" * 4096] * 16 + ["x"]
        mutations.append(over_encoded)
        for document in mutations:
            with self.subTest(argv=document["checks"][0]["argv"][:2]):
                with self.assertRaises(ContractError):
                    parse_contract(encode_document(document))

    def test_assertion_array_overflow_is_rejected(self) -> None:
        document = clone_document()
        patterns = [f"pattern-{index}" for index in range(101)]
        set_assertions(
            document,
            stdout={"contains": patterns, "not_contains": [], "regex": [], "not_regex": []},
        )
        self.assert_contract_error(encode_document(document), "array_bounds")

    def test_contract_byte_limit_exact_boundary_and_overflow(self) -> None:
        valid = encode_document(clone_document())
        raw_at_limit = valid + b" " * (MAX_CONTRACT_BYTES - len(valid))
        contract = parse_contract(raw_at_limit)
        self.assertEqual(len(contract.raw_bytes), MAX_CONTRACT_BYTES)
        with self.assertRaises(ContractError) as caught:
            parse_contract(raw_at_limit + b" ")
        self.assertEqual(caught.exception.category, "contract_too_large")

    def test_bounded_file_read_rejects_growth_beyond_injected_limit(self) -> None:
        raw = encode_document(clone_document())
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            path.write_bytes(raw + b" " * 32)
            with self.assertRaises(ContractError) as caught:
                load_contract(path, limits=ContractLimits(max_contract_bytes=len(raw)))
        self.assertEqual(caught.exception.category, "contract_too_large")

    def test_injected_mapping_limit_exact_boundary_and_overflow(self) -> None:
        document = clone_document()
        raw = encode_document(document)
        self.assertEqual(len(parse_contract(raw, limits=ContractLimits(max_mappings=1)).mappings), 1)
        with self.assertRaises(ContractError) as caught:
            parse_contract(raw, limits=ContractLimits(max_mappings=0))
        self.assertEqual(caught.exception.category, "array_bounds")

    def test_injected_nesting_limit_boundary(self) -> None:
        document = clone_document()
        nested: object = 0
        for _ in range(31):
            nested = [nested]
        document["extra"] = nested
        raw = encode_document(document)
        error = self.assert_contract_error(raw, "unknown_field")
        self.assertIn("extra", str(error))
        deeper: object = 0
        for _ in range(32):
            deeper = [deeper]
        too_deep_document = clone_document()
        too_deep_document["extra"] = deeper
        self.assert_contract_error(encode_document(too_deep_document), "excessive_nesting")

    def test_malformed_json_is_controlled(self) -> None:
        error = self.assert_contract_error(b"{", "malformed_json")
        self.assertNotIsInstance(error.__cause__, AssertionError)

    def test_invalid_utf8_is_controlled(self) -> None:
        self.assert_contract_error(b"\xff", "invalid_utf8")

    def test_duplicate_root_key_is_rejected(self) -> None:
        self.assert_contract_error(
            b'{"schema_version":"1.0","schema_version":"1.0"}',
            "duplicate_key",
        )

    def test_duplicate_nested_key_is_rejected(self) -> None:
        self.assert_contract_error(
            b'{"requirements":[{"id":"R","id":"R","description":"x"}]}',
            "duplicate_key",
        )

    def test_unknown_fields_at_each_object_level_are_rejected(self) -> None:
        mutations = []
        root = clone_document()
        root["unknown"] = 1
        mutations.append(root)
        requirement = clone_document()
        requirement["requirements"][0]["unknown"] = 1
        mutations.append(requirement)
        check = clone_document()
        check["checks"][0]["unknown"] = 1
        mutations.append(check)
        stream = clone_document()
        stream["checks"][0]["assertions"]["stdout"]["unknown"] = []
        mutations.append(stream)
        assertions = clone_document()
        assertions["checks"][0]["assertions"]["unknown"] = {}
        mutations.append(assertions)
        mapping = clone_document()
        mapping["mappings"][0]["unknown"] = 1
        mutations.append(mapping)
        for document in mutations:
            with self.subTest(document=document):
                self.assert_contract_error(encode_document(document), "unknown_field")

    def test_missing_fields_at_each_object_level_are_rejected(self) -> None:
        mutations = []
        root = clone_document()
        del root["title"]
        mutations.append(root)
        requirement = clone_document()
        del requirement["requirements"][0]["description"]
        mutations.append(requirement)
        check = clone_document()
        del check["checks"][0]["cwd"]
        mutations.append(check)
        assertions = clone_document()
        del assertions["checks"][0]["assertions"]["stderr"]
        mutations.append(assertions)
        stream = clone_document()
        del stream["checks"][0]["assertions"]["stdout"]["regex"]
        mutations.append(stream)
        mapping = clone_document()
        del mapping["mappings"][0]["check_id"]
        mutations.append(mapping)
        for document in mutations:
            with self.subTest(document=document):
                self.assert_contract_error(encode_document(document), "missing_field")

    def test_wrong_field_types_are_rejected(self) -> None:
        mutations = []

        def mutate_top(key: str, value: object) -> None:
            document = clone_document()
            document[key] = value
            mutations.append((f"top.{key}", document))

        def mutate_requirement(key: str, value: object) -> None:
            document = clone_document()
            document["requirements"][0][key] = value
            mutations.append((f"requirement.{key}", document))

        def mutate_check(key: str, value: object) -> None:
            document = clone_document()
            document["checks"][0][key] = value
            mutations.append((f"check.{key}", document))

        mutate_top("schema_version", 1)
        mutate_top("assignment_id", 1)
        mutate_top("assignment_version", 1)
        mutate_top("title", 1)
        mutate_top("requirements", {})
        mutate_top("checks", "not-an-array")
        mutate_top("mappings", {})
        mutate_requirement("id", 1)
        mutate_requirement("description", 1)
        mutate_check("id", 1)
        mutate_check("description", 1)
        mutate_check("argv", "not-an-array")
        mutate_check("cwd", 1)
        mutate_check("timeout_seconds", "1")
        mutate_check("expected_exit_code", "0")
        mutate_check("assertions", [])

        document = clone_document()
        document["checks"][0]["argv"][0] = 1
        mutations.append(("argv.entry", document))
        document = clone_document()
        document["checks"][0]["assertions"]["stdout"] = None
        mutations.append(("assertions.stdout", document))
        document = clone_document()
        document["checks"][0]["assertions"]["stderr"]["contains"] = "not-an-array"
        mutations.append(("assertions.stderr.contains", document))
        document = clone_document()
        document["mappings"][0]["requirement_id"] = 1
        mutations.append(("mapping.requirement_id", document))
        document = clone_document()
        document["mappings"][0]["check_id"] = None
        mutations.append(("mapping.check_id", document))

        for field, document in mutations:
            with self.subTest(field=field):
                with self.assertRaises(ContractError) as caught:
                    parse_contract(encode_document(document))
                self.assertEqual(caught.exception.category, "wrong_type")

    def test_boolean_numeric_fields_are_rejected(self) -> None:
        for key in ("timeout_seconds", "expected_exit_code", "output_limit_bytes"):
            document = clone_document()
            document["checks"][0][key] = True
            with self.subTest(key=key):
                with self.assertRaises(ContractError) as caught:
                    parse_contract(encode_document(document))
                self.assertEqual(caught.exception.category, "wrong_type")

    def test_nan_and_infinity_constants_are_rejected(self) -> None:
        for constant in (b"NaN", b"Infinity", b"-Infinity"):
            raw = encode_document(clone_document()).replace(b'"timeout_seconds":1', b'"timeout_seconds":' + constant)
            with self.subTest(constant=constant):
                self.assert_contract_error(raw, "invalid_number")

    def test_overflowed_numeric_literal_is_rejected(self) -> None:
        raw = encode_document(clone_document()).replace(b'"timeout_seconds":1', b'"timeout_seconds":1e999')
        self.assert_contract_error(raw, "invalid_number")

    def test_integer_literal_beyond_parser_limit_is_rejected_as_invalid_number(self) -> None:
        raw = encode_document(clone_document()).replace(
            b'"timeout_seconds":1',
            b'"timeout_seconds":' + b"9" * 5000,
        )
        self.assert_contract_error(raw, "invalid_number")

    def test_unsupported_schema_version_is_rejected(self) -> None:
        document = clone_document()
        document["schema_version"] = "2.0"
        self.assert_contract_error(encode_document(document), "unsupported_version")

    def test_lone_surrogate_value_is_rejected(self) -> None:
        raw = encode_document(clone_document()).replace(b"Minimal valid test contract", b"bad\\ud800")
        self.assert_contract_error(raw, "invalid_unicode")

    def test_lone_surrogate_key_is_rejected(self) -> None:
        raw = encode_document(clone_document()).replace(
            b'"title":', b'"\\ud800":0,"title":'
        )
        self.assert_contract_error(raw, "invalid_unicode")

    def test_excessive_depth_is_rejected_at_default_limit(self) -> None:
        raw = b"[" * 33 + b"0" + b"]" * 33
        self.assert_contract_error(raw, "excessive_nesting")

    def test_invalid_identifier_suffix_newline_and_unicode_are_rejected(self) -> None:
        for field, value in (
            ("assignment_id", "ET001!"),
            ("assignment_id", "ET001\n"),
            ("requirement_id", "REQ-é"),
            ("check_id", "CHECK-ONE\n"),
        ):
            document = clone_document()
            if field == "assignment_id":
                document[field] = value
            elif field == "requirement_id":
                document["requirements"][0]["id"] = value
            else:
                document["checks"][0]["id"] = value
            with self.subTest(field=field, value=value):
                self.assert_contract_error(encode_document(document), "invalid_identifier")

    def test_duplicate_requirement_ids_are_rejected(self) -> None:
        document = clone_document()
        document["requirements"].append(dict(document["requirements"][0]))
        self.assert_contract_error(encode_document(document), "duplicate_id")

    def test_duplicate_check_ids_are_rejected(self) -> None:
        document = clone_document()
        document["checks"].append(dict(document["checks"][0]))
        self.assert_contract_error(encode_document(document), "duplicate_id")

    def test_duplicate_mapping_pair_is_rejected(self) -> None:
        document = clone_document()
        document["mappings"].append(dict(document["mappings"][0]))
        self.assert_contract_error(encode_document(document), "duplicate_mapping")

    def test_dangling_requirement_and_check_references_are_rejected(self) -> None:
        for field, value in (("requirement_id", "MISSING-R"), ("check_id", "MISSING-C")):
            document = clone_document()
            document["mappings"][0][field] = value
            with self.subTest(field=field):
                self.assert_contract_error(encode_document(document), "dangling_reference")

    def test_orphan_check_is_rejected(self) -> None:
        document = clone_document()
        extra = dict(document["checks"][0])
        extra["id"] = "CHECK-TWO"
        document["checks"].append(extra)
        self.assert_contract_error(encode_document(document), "orphan_check")

    def test_uncovered_requirement_is_rejected(self) -> None:
        document = clone_document()
        document["requirements"].append({"id": "REQ-TWO", "description": "Uncovered."})
        self.assert_contract_error(encode_document(document), "uncovered_requirement")

    def test_each_empty_top_level_array_is_rejected(self) -> None:
        for field in ("requirements", "checks", "mappings"):
            document = clone_document()
            document[field] = []
            with self.subTest(field=field):
                self.assert_contract_error(encode_document(document), "array_bounds")

    def test_invalid_regex_is_rejected_during_validation(self) -> None:
        document = clone_document()
        set_assertions(document, stdout={"contains": [], "not_contains": [], "regex": ["["], "not_regex": []})
        self.assert_contract_error(encode_document(document), "invalid_regex")

    def test_regex_compilation_recursion_and_overflow_are_controlled(self) -> None:
        patterns = ["(" * 1024, "a{" + ("9" * 40) + "}"]
        for pattern in patterns:
            document = clone_document()
            set_assertions(
                document,
                stdout={"contains": [], "not_contains": [], "regex": [pattern], "not_regex": []},
            )
            with self.subTest(pattern=pattern[:8]):
                self.assert_contract_error(encode_document(document), "invalid_regex")

    def test_identical_required_forbidden_literal_is_rejected(self) -> None:
        document = clone_document()
        set_assertions(
            document,
            stdout={"contains": ["same"], "not_contains": ["same"], "regex": [], "not_regex": []},
        )
        self.assert_contract_error(encode_document(document), "contradictory_assertions")

    def test_required_literal_containing_forbidden_literal_is_rejected(self) -> None:
        document = clone_document()
        set_assertions(
            document,
            stdout={"contains": ["abcdef"], "not_contains": ["bcd"], "regex": [], "not_regex": []},
        )
        self.assert_contract_error(encode_document(document), "contradictory_assertions")

    def test_identical_required_forbidden_regex_is_rejected(self) -> None:
        document = clone_document()
        set_assertions(
            document,
            stdout={"contains": [], "not_contains": [], "regex": ["a+"], "not_regex": ["a+"]},
        )
        self.assert_contract_error(encode_document(document), "contradictory_assertions")

    def test_expected_digest_match_and_mismatch(self) -> None:
        raw = encode_document(clone_document())
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(parse_contract(raw, expected_sha256=digest.upper()).sha256, digest)
        self.assert_contract_error(raw, "digest_mismatch", expected_sha256="0" * 64)

    def test_invalid_expected_digest_syntax_is_rejected(self) -> None:
        raw = encode_document(clone_document())
        for digest in ("", "a" * 63, "g" * 64, "a" * 64 + "\n", "é" * 32):
            with self.subTest(digest=digest):
                self.assert_contract_error(raw, "invalid_digest", expected_sha256=digest)

    def test_contract_changed_after_load_fails_recheck(self) -> None:
        raw = encode_document(clone_document())
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            path.write_bytes(raw)
            contract = load_contract(path)
            recheck_contract(contract)
            path.write_bytes(raw + b" ")
            with self.assertRaises(ContractChangedError) as caught:
                recheck_contract(contract)
            self.assertEqual(caught.exception.category, "contract_changed")


if __name__ == "__main__":
    unittest.main()
