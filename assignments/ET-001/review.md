# ET-001 Verification Core — Review Package

**Checkpoint: OWNER REVIEW REQUIRED.** ET-001 work and author-side verification
are recorded here. This is not an independent review, owner acceptance, a
software release, a CLI acceptance test, or authorization to begin ET-002.

## Result

Implemented within ET-001 scope:

- strict, bounded JSON contract loading and immutable v1 models;
- target-root, cwd, evidence-root, and contract-file path validation;
- Linux argv subprocess execution with separate bounded output capture,
  exact exit comparison, timeout/interruption handling, and process-group
  cleanup;
- setuptools package metadata with no runtime dependencies and no console
  entry point;
- permanent `unittest` contract/path tests and real subprocess integration
  tests.

CLI orchestration, assertion evaluation, aggregate outcomes, persistent
evidence, reporting, and release claims remain deferred. No ET-002 work was
started.

## Requirement-to-test evidence

The test names below are retained in the authorized test suite. Contract errors
are checked by exact `ContractError.category`; runner failures are checked by
their error reason/flags and process state.

### R01–R03 — Architecture and contract core

| Requirement | Evidence |
|---|---|
| R01 | `ARCHITECTURE.md` was revised before source implementation; the approved amendments and ET-002 deferrals are normative. |
| R02 | `tests/test_contract.py`: `test_returned_models_are_immutable`, `test_contract_byte_limit_exact_boundary_and_overflow`, `test_bounded_file_read_rejects_growth_beyond_injected_limit`, `test_expected_digest_match_and_mismatch`, `test_invalid_expected_digest_syntax_is_rejected`, `test_contract_changed_after_load_fails_recheck`; API and error-category documentation is in `ARCHITECTURE.md` §3. |
| R03-01 | `test_valid_et000_illustrative_contract_and_shared_mappings` |
| R03-02 | `test_empty_nonzero_argv_argument_is_preserved` |
| R03-03 | `test_minimal_fixture_accepts_empty_assertions` |
| R03-04 | `test_regex_that_matches_empty_output_is_accepted` |
| R03-05 | `test_numeric_and_output_limit_inclusive_boundaries`, `test_string_argv_and_assertion_size_boundaries`, `test_argv_count_and_assertion_array_count_boundaries`; rejection sides are covered by `test_numeric_fields_reject_values_outside_inclusive_boundaries`, `test_argv_empty_program_nul_oversize_and_count_overflow_are_rejected`, and `test_assertion_array_overflow_is_rejected`. |
| R03-06 | `test_production_resource_defaults_are_documented_values`, `test_requirements_and_checks_exact_production_array_boundaries`, `test_contract_byte_limit_exact_boundary_and_overflow`, `test_production_default_output_limit_is_exact`; mapping count has a small injected boundary test plus assertion of the production constant. |
| R03-07 | `test_malformed_json_is_controlled` |
| R03-08 | `test_invalid_utf8_is_controlled` |
| R03-09 | `test_duplicate_root_key_is_rejected` |
| R03-10 | `test_duplicate_nested_key_is_rejected` |
| R03-11 | `test_unknown_fields_at_each_object_level_are_rejected` |
| R03-12 | `test_missing_fields_at_each_object_level_are_rejected` |
| R03-13 | `test_wrong_field_types_are_rejected` |
| R03-14 | `test_boolean_numeric_fields_are_rejected` |
| R03-15 | `test_nan_and_infinity_constants_are_rejected` |
| R03-16 | `test_overflowed_numeric_literal_is_rejected`, `test_integer_literal_beyond_parser_limit_is_rejected_as_invalid_number` |
| R03-17 | `test_unsupported_schema_version_is_rejected` |
| R03-18 | `test_lone_surrogate_value_is_rejected` |
| R03-19 | `test_lone_surrogate_key_is_rejected` |
| R03-20 | `test_excessive_depth_is_rejected_at_default_limit`, `test_injected_nesting_limit_boundary` |
| R03-21–23 | `test_invalid_identifier_suffix_newline_and_unicode_are_rejected` covers invalid suffix, newline suffix, and Unicode identifiers as independent subcases. |
| R03-24 | `test_duplicate_requirement_ids_are_rejected` |
| R03-25 | `test_duplicate_check_ids_are_rejected` |
| R03-26 | `test_duplicate_mapping_pair_is_rejected` |
| R03-27 | `test_dangling_requirement_and_check_references_are_rejected` covers each reference independently. |
| R03-28 | `test_orphan_check_is_rejected` |
| R03-29 | `test_uncovered_requirement_is_rejected` |
| R03-30 | `test_each_empty_top_level_array_is_rejected` |
| R03-31 | `test_invalid_regex_is_rejected_during_validation`, `test_regex_compilation_recursion_and_overflow_are_controlled` |
| R03-32 | `test_identical_required_forbidden_literal_is_rejected`, `test_identical_required_forbidden_regex_is_rejected` |
| R03-33 | `test_required_literal_containing_forbidden_literal_is_rejected` |
| R03-34 | `test_expected_digest_match_and_mismatch` |
| R03-35 | `test_invalid_expected_digest_syntax_is_rejected` covers malformed length, non-ASCII hex, and non-hex characters. |
| R03-36 | `test_contract_changed_after_load_fails_recheck` |

### R04 — Path validation

| Requirement | Evidence |
|---|---|
| R04-01–02 | `tests/test_paths.py`: `test_missing_root_is_rejected`, `test_non_directory_root_is_rejected` |
| R04-03–04 | `test_missing_cwd_is_rejected`, `test_non_directory_cwd_is_rejected` |
| R04-05 | `test_absolute_cwd_is_rejected` |
| R04-06 | `test_parent_traversal_is_rejected` |
| R04-07 | `test_empty_path_components_are_rejected` |
| R04-08 | `test_control_characters_are_rejected` |
| R04-09 | `test_symlink_to_inside_root_is_rejected` |
| R04-10 | `test_symlink_to_outside_root_is_rejected` |
| R04-11 | `tests/test_runner.py::test_cwd_revalidation_prevents_launch_after_symlink_replacement` first validates cwd, mutates it to a symlink, then confirms rejection and absence of the child-created marker. |
| R04-12–13 | `test_fifo_contract_is_rejected_without_blocking`, `test_nonregular_contract_directory_is_rejected` |
| R04-14 | `test_contract_symlink_is_rejected` |
| R04-15–16 | `test_evidence_root_inside_target_is_rejected`, `test_target_inside_evidence_root_is_rejected` |
| R04-17 | `test_missing_evidence_root_is_rejected_without_creation` |

### R05 — Real subprocess runner cases

All runner cases below execute child programs with `sys.executable`, except
where an executable-lookup fixture is the behavior under test.

| Requirement | Evidence |
|---|---|
| R05-01 | `tests/test_runner.py::test_normal_zero_exit_and_exact_comparison` |
| R05-02 | `test_exact_expected_nonzero_exit` |
| R05-03 | `test_incorrect_nonzero_exit_does_not_match` |
| R05-04 | `test_empty_argument_is_preserved_by_real_child` |
| R05-05 | `test_stdout_and_stderr_are_separate` |
| R05-06 | `test_child_runs_in_explicit_cwd` |
| R05-07 | `test_child_stdin_is_eof` |
| R05-08 | `test_environment_allowlist_excludes_other_parent_variables` |
| R05-09 | `test_absent_path_uses_os_defpath` |
| R05-10 | `test_shell_metacharacters_are_passed_literally` |
| R05-11 | `test_missing_executable_is_a_launch_error` |
| R05-12 | `test_permission_error_is_a_launch_error` |
| R05-13 | `test_signal_termination_never_matches_expected_exit` |
| R05-14 | `test_invalid_utf8_is_error_and_raw_bytes_are_retained` |
| R05-15 | `test_timeout_cleans_direct_child` |
| R05-16 | `test_simultaneous_stdout_stderr_flood_is_bounded` |
| R05-17 | `test_exact_per_stream_output_limit_is_not_overflow`, `test_production_default_output_limit_is_exact` |
| R05-18 | `test_stdout_overflow_is_bounded_and_errors` |
| R05-19 | `test_stderr_overflow_is_bounded_and_errors` |
| R05-20 | `test_parent_exit_with_descendant_holding_pipes_is_error_and_cleans_group` |
| R05-21 | `test_parent_exit_with_descendant_closed_pipes_is_error_and_cleans_group` |
| R05-22 | `test_keyboard_interrupt_cleans_child_and_returns_interrupted_result` |
| R05-23 | `test_repeated_execution_does_not_leak_descriptors_or_children`; child states are checked through `/proc`, treating zombies as non-live. |
| Runner metadata | `test_execution_metadata_is_complete_and_child_has_new_session` checks exact argv/cwd, environment names, UTC timestamps, duration, exit/signal fields, raw output, flags, and a distinct Linux session. `test_relative_path_entry_resolves_from_child_cwd` verifies relative PATH behavior. |

### R06 — Verification, scope, and checkpoint

| Requirement | Evidence |
|---|---|
| R06-01 | `test_cwd_revalidation_prevents_launch_after_symlink_replacement` verifies the marker remains absent; the case is also retained in the actual subprocess suite. |
| R06-02 | Full required unittest command below: exit 0, 92 tests, no failures/errors. |
| R06-03 | Final Git inventory, whitespace/final-newline inspection, and authorized-scope review recorded in `assignment-progress.md`. |
| R06-04 | All five protected ET-000 SHA-256 values match the preflight values in `assignment-progress.md`. |
| R06-05 | `git rev-parse HEAD` remains `026c3ed6a2a07d08100c30737d370dea8b75c9c4`; no Git write command was run. |
| R06-06 | This report, `PROGRESS.md`, `TODO.md`, and `assignment-progress.md` record the ET-001 checkpoint and ET-002 work. |

## Verification record

- Required full suite:
  `timeout --kill-after=5s 60s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
  → exit 0; **92 tests passed**, 0 failures, 0 errors; elapsed 4.187 seconds.
- Packaging/source metadata check parsed `pyproject.toml`, confirmed
  `setuptools.build_meta`, `requires-python >=3.10`, empty runtime dependencies,
  no project console script, and imported `engtools` from `PYTHONPATH=src`
  → PASS.
- Python 3.10 was not available (`python3.10` not found); compatibility is
  therefore unverified. Python 3.14.4 was used.
- Baseline suite discovery before implementation exited 1 because `tests/`
  did not yet exist; no baseline software suite was present.
- No dependencies were installed; no network, sudo, Git writes, or builds were
  used. No CLI/validate/verify/report acceptance was attempted because CLI is
  deferred to ET-002.
- Subprocess fixtures used explicit `subprocess.run(..., timeout=...)`; the
  full suite used an outer 60-second timeout. Post-run process inspection found
  no remaining test or fixture processes.

## Scope, limitations, and owner action

- Protected inputs and all five ET-000 files remained unchanged.
- The unrelated pre-existing untracked
  `sessions/session-ff0adfbc-89c8-4613-b216-1d399c06eb56.md` and supplied
  untracked ET-001 assignment were preserved.
- The runner is process-group cleanup, not confinement. Escaped descendants,
  same-account races, arbitrary child filesystem access, and children that
  change target files remain limitations.
- Assertions are validated/compiled but not evaluated. ET-001 has no CLI,
  run orchestration, aggregate 256 MiB budget, evidence publication, or
  historical reporting.
- Independent review and explicit owner approval remain outstanding. Stop at
  **OWNER REVIEW REQUIRED**; do not begin ET-002.
