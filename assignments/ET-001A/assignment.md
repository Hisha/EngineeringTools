# ET-001A — Final core corrections

Owner authorizes this focused correction pass. Continue directly from the existing uncommitted ET-001 implementation. Do not restart or redesign it. Read ET-001 assignment and current source/tests. Preserve existing work and protected ET-000 inputs. The existing PROJECT.md documentation change is explicitly authorized for this pass; inspect it for unrelated changes.

## Required corrections

1. Enforce monotonic timeout throughout execution and normal-exit output draining; never return a successful exit match after deadline expiry. Preserve bounded cleanup.
2. Reject final-component evidence-root symlinks, including trailing-slash spelling; retain existing overlap and directory checks.
3. Treat unexpected pipe read errors as execution ERROR, retaining partial bytes. Distinguish nonblocking would-block and EOF from actual errors.
4. Protect the complete post-launch lifecycle, including selector creation and registration, with bounded cleanup on exceptions and interruption. Ensure partially initialized resources are safely closed. Do not signal unrelated processes.
5. Make timeout and interrupt tests reliable: synchronize interrupt delivery with child readiness, allow reasonable startup time for timeout fixtures, retain independent watchdogs and observed cleanup assertions. Replace unavailable /proc task children interface with a suitable Linux process inventory or equivalent observed PID checks; do not silently skip cleanup verification.

## Scope and verification

Edit only affected core modules, tests/fixtures, relevant architecture/status documentation and assignments/ET-001A/assignment-progress.md and review.md. Preserve all 92 existing test cases and their intended assertions; fixture reliability corrections are permitted. Add focused permanent regression tests for corrections 1–4, including injected pipe read and setup failures. Reproduce defects before correction where practical. No ET-002 implementation, installation, network, sudo, Git writes or changes to other projects. Preserve unrelated dirty files. Record baseline HEAD and protected hashes; verify them at completion. Run:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Record actual exit code, count, failures, and scope/hygiene checks. Keep progress and review concise, consistent with applicable engineering-discipline instructions; do not spend time duplicating test logs or writing lengthy design proposals. Report any unresolved defect explicitly. Stop at owner review checkpoint. No further approval is needed within this authorized correction scope.
