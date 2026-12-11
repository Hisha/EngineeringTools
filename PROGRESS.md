# Project Progress

## Current checkpoint

**ET-001A corrections implemented and verified — OWNER REVIEW REQUIRED.**
ET-000 has been accepted. Contract loading, path validation, bounded
subprocess execution, and the focused correction regressions are covered by
the permanent suite. No CLI or evidence workflow is available before ET-002.

## Environment and repository baseline

- Repository path: `/home/smithkt/git/EngineeringTools`
- Local Python: `Python 3.14.4`
- Local Git: `git version 2.53.0`
- Full ET-001 suite: 92 tests passed under the required 60-second outer timeout.
- ET-001A full suite: 98 tests passed, with 0 failures and 0 errors.
- Python 3.10 was not available locally; compatibility remains unverified.
- ET-001 baseline HEAD: `026c3ed6a2a07d08100c30737d370dea8b75c9c4`, branch
  `main`; Python 3.14.4 and Git 2.53.0.
- The two assignment input files were hashed before documentation edits; their initial hashes are recorded in `assignments/ET-000/assignment-progress.md`.

## Design checkpoint

The approved design is Linux-first, Python 3.10+, standard-library runtime,
strict versioned JSON contract, structured argv, bounded child processes,
derived outcomes, and per-run evidence. See [ARCHITECTURE.md](ARCHITECTURE.md).
ET-001/ET-002 implementation boundaries and outstanding work are in
[TODO.md](TODO.md).

## Next action

Owner review of `assignments/ET-001A/review.md` is the current checkpoint.
Do not begin ET-002 without the required independent review and explicit owner
authorization.
