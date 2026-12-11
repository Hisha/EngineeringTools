# ET-001A — Final Core Corrections

**Checkpoint: OWNER REVIEW REQUIRED.** This records implementation and author-side
verification only. It is not independent review or owner acceptance. No ET-002
work was started.

## Result

- The monotonic execution deadline remains active during normal-exit draining;
  an expired deadline cannot produce a matching exit result.
- Evidence-root validation rejects final-component symlinks, including
  trailing-slash spellings, while retaining existing overlap and directory
  checks.
- Unexpected pipe read errors now produce an execution error and retain bytes
  already captured. Would-block and EOF remain normal pipe states.
- Selector creation, registration, and the post-launch lifecycle are covered
  by bounded cleanup. Both pipe streams are closed even after partial setup;
  cleanup targets only the launched process group.
- Timeout/interruption fixtures allow child startup, interrupt only after the
  child publishes its PID marker, retain an outer watchdog, and verify observed
  process cleanup. Repeated-run cleanup uses Linux `/proc/*/stat` direct-child
  PID inventory instead of the unavailable task-children interface.

## Requirement evidence

| Requirement | Permanent test/evidence |
|---|---|
| A01 — Deadline through normal drain | `tests/test_runner.py::test_deadline_expiry_during_normal_exit_drain_never_matches` |
| A02 — Evidence-root symlink spellings | `tests/test_paths.py::test_evidence_root_final_symlink_is_rejected_with_trailing_slash`; existing overlap and missing/non-directory cases retained |
| A03 — Read failure, partial bytes, would-block and EOF | `test_unexpected_pipe_read_error_retains_partial_output_and_cleans_child`, `test_nonblocking_would_block_is_not_a_pipe_read_error`, and existing normal-exit capture tests |
| A04 — Post-launch setup, cleanup and process scope | `test_selector_creation_failure_cleans_child_and_not_unrelated_process`, `test_partial_pipe_registration_failure_closes_all_streams`, injected read failure, and synchronized KeyboardInterrupt cleanup test |
| A05 — Reliable fixtures and observed cleanup | `test_timeout_cleans_direct_child`, `test_keyboard_interrupt_cleans_child_and_returns_interrupted_result`, `test_repeated_execution_does_not_leak_descriptors_or_children` |
| A06 — Preserve suite and retain regressions | Required full suite: **98 tests**, including all prior 92 cases and six focused additions |
| A07 — Scope and protected inputs | Final HEAD, protected hashes, inventory, hygiene, and process checks recorded in `assignment-progress.md` |

## Verification

Required command:

```text
timeout --kill-after=5s 60s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Result: **exit 0; 98 tests passed; 0 failures; 0 errors; 6.226 seconds.**
The pre-correction suite also passed all 92 existing tests. Focused red tests
reproduced the deadline-drain, final symlink, and unexpected read-error defects
before their corrections.

## Limits and checkpoint

Python 3.10 compatibility remains unverified; execution used Python 3.14.4.
The runner remains process-group cleanup, not a sandbox, and same-account
filesystem/process races remain outside this correction scope. No unresolved
ET-001A defect was observed in the required verification. Stop here for owner
review.
