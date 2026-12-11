# Project Progress

## Current checkpoint

**ET-002 v0.1.0 MVP implemented and regression-verified — OWNER REVIEW REQUIRED.**
ET-000, ET-001, and ET-001A are accepted. ET-002 adds the operational CLI,
bounded assertion evaluation and aggregate capture, persistent evidence,
historical reporting, and a runnable pass/fail example. No release acceptance is
claimed; stop here until owner review and explicit authorization for later work.

## Environment and verification

- Repository path: `/home/smithkt/git/EngineeringTools`
- Local Python: `Python 3.14.4`; Python 3.10 compatibility remains unverified.
- ET-002 full command:
  `timeout --kill-after=5s 120s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
- ET-002 result: 133 tests passed, 0 failures, 0 errors.
- The documented example was run from a temporary copy: validate 0, verify/report
  PASS 0, intentional verify/report FAIL 1. Its evidence remained external to
  the target directory. Exact run paths and other requirement evidence are in
  `assignments/ET-002/assignment-progress.md`.

## Scope and trust boundary

The CLI executes owner-declared argv commands but is not a sandbox. Captured
outputs may contain secrets; evidence hashes are not authentication against
same-account tampering. Historical reports do not validate current source files
or establish owner acceptance. Deferred lifecycle, source inventory, isolation,
MCP/OpenCode integration, and real-project acceptance remain out of scope.

See [assignments/ET-002/review.md](assignments/ET-002/review.md) for the owner
review package and [TODO.md](TODO.md) for deferred work.
