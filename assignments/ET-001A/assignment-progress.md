# ET-001A Assignment Progress

## Baseline and scope

- Assignment: `assignments/ET-001A/assignment.md`; focused correction pass
  explicitly authorized there. Preserve the existing uncommitted ET-001 work.
- Baseline HEAD/branch: `026c3ed6a2a07d08100c30737d370dea8b75c9c4` / `main`.
- Environment: Python 3.14.4; Git 2.53.0. Python 3.10 compatibility remains
  unverified.
- Existing modified ET-001 docs/source/tests and supplied untracked
  `assignments/ET-001`, `assignments/ET-001A/assignment.md`, `pyproject.toml`,
  `src/`, `tests/`, and session notes are preserved. No ignored files were
  listed in the ET-001 baseline record.
- Protected ET-000 SHA-256 values are recorded in
  `assignments/ET-001/assignment-progress.md`; initial check here matched all
  five values.
- Authorized ET-001A files: affected runner/path modules and their tests,
  relevant architecture/status docs, and this assignment's `assignment-progress.md`
  and `review.md`. No ET-002 work, installation, network, sudo, Git writes, or
  changes to other projects.

## Requirement register

Statuses: PENDING, IMPLEMENTED, VERIFIED, FAILED, BLOCKED, OWNER-WAIVED.

| ID | Assignment requirement / case | Verification | Expected | Actual / evidence | Status |
|---|---|---|---|---|---|
| A01 | Monotonic deadline covers execution and normal-exit output draining | Regression test and full suite | Deadline expiry always errors; no successful exit match | `test_deadline_expiry_during_normal_exit_drain_never_matches`; full suite 98 passed | VERIFIED |
| A02 | Reject final-component evidence-root symlinks, including trailing slash; preserve overlap and directory checks | Path unit tests | Both symlink spellings reject; existing checks remain | `test_evidence_root_final_symlink_is_rejected_with_trailing_slash`; existing overlap, missing-root, and directory tests retained | VERIFIED |
| A03 | Unexpected pipe read errors are execution ERROR and retain partial bytes; would-block and EOF are distinct non-errors | Injected read-error and pipe-state tests | Partial output retained; explicit ERROR; normal nonblocking/EOF behavior preserved | `test_unexpected_pipe_read_error_retains_partial_output_and_cleans_child`, `test_nonblocking_would_block_is_not_a_pipe_read_error`, and normal EOF subprocess cases pass | VERIFIED |
| A04 | Entire post-launch setup/lifecycle is exception- and interruption-safe; bounded cleanup; partial resources close; unrelated processes are never signaled | Injected selector creation/registration/read failures, interruption, PID state | Bounded cleanup, controlled ERROR/interruption, closed resources, child cleanup, unrelated PID survives | Selector-creation and partial-registration regressions pass; read-error and synchronized KeyboardInterrupt cleanup pass; unrelated process observed alive | VERIFIED |
| A05 | Timeout/interruption fixture readiness is synchronized; independent watchdogs and observed cleanup checks remain; replace `/proc/.../task/.../children` with suitable Linux PID inventory | Subprocess regressions and full suite | Reliable startup/readiness and directly observed child cleanup; no silent skip | Timeout fixture allows 2 seconds for startup; interrupt starts after child PID marker; subprocess watchdog retained; repeated-run check inventories `/proc/*/stat` direct-child PIDs | VERIFIED |
| A06 | Preserve all existing 92 tests and intended assertions; add permanent focused regression cases for A01–A04, including injected read/setup failures | Full required unittest command | All existing and new tests pass; report exact count/failures/exit | Required command exited 0: 98 tests, 0 failures, 0 errors; six focused test cases added and all prior cases retained | VERIFIED |
| A07 | Preserve ET-000 files, baseline HEAD, unrelated dirty state; inspect scope/hygiene and accurately report checkpoint | Final hashes, Git inspection, whitespace/newline and process checks | Protected inputs and HEAD unchanged; this pass only changes authorized files; stop at owner review | HEAD remains `026c3ed6a2a07d08100c30737d370dea8b75c9c4`; all five ET-000 hashes match baseline; pre-existing unrelated dirty files remain preserved | VERIFIED |

## Work log

- Read ET-001 and ET-001A assignments, architecture, project checkpoint,
  source/tests, and ET-001 review. ET-001A explicitly authorizes this pass and
  stops at its owner-review checkpoint.
- Baseline full suite:
  `timeout --kill-after=5s 60s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
  → exit 0; 92 tests, 0 failures/errors.
- Before fixes, focused regressions reproduced acceptance of both evidence-root
  symlink spellings, successful exit after the drain deadline, and failure to
  report an injected pipe read error. An initial would-block test injection
  intercepted `Popen`'s private setup pipe; the fixture was corrected to arm
  after launch, then verified alongside normal EOF behavior.
- Required final full suite:
  `timeout --kill-after=5s 60s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
  → exit 0; 98 tests, 0 failures/errors, 6.226 seconds.
- Scope: affected files are the runner/path modules, their tests, relevant
  architecture/status docs, and this ET-001A progress/review package. The
  original ET-001 work and unrelated dirty files were preserved. No Git writes,
  installation, network, sudo, or other-project changes.
- Final validation: `git diff --check` exited 0; all five protected hashes and
  HEAD matched baseline. No bytecode directories or fixture/test processes
  remained after the suite. Checkpoint: **OWNER REVIEW REQUIRED**; no ET-002
  work started.
