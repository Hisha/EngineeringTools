# Project Progress

## Current checkpoint

**Phase 0 — requirements and architecture; design-only.** ET-000 design documents have been prepared for owner review. No implementation, package metadata, executable verifier, or test suite exists. Do not start ET-001 until the owner reviews and authorizes the design.

## Environment and repository baseline

- Repository path: `/home/smithkt/git/EngineeringTools`
- Local Python: `Python 3.14.4`
- Local Git: `git version 2.53.0`
- Initial Git state: unborn `master` branch, no commit/HEAD; only the supplied `assignments/ET-000/assignment.md` and `project-brief.md` appeared as untracked, non-ignored files.
- The two assignment input files were hashed before documentation edits; their initial hashes are recorded in `assignments/ET-000/assignment-progress.md`.

## Design checkpoint

The proposed initial release is Linux-first, Python 3.10+, standard-library runtime, strict versioned JSON contract, structured argv, bounded child processes, derived outcomes, and per-run evidence. See [ARCHITECTURE.md](ARCHITECTURE.md). Material owner decisions and limitations are listed in [TODO.md](TODO.md) and [assignments/ET-000/design-review.md](assignments/ET-000/design-review.md).

## Next action

Owner reviews the design review and associated documents, resolves or accepts the open decisions, and explicitly authorizes a separate ET-001 implementation assignment. Until then, no implementation work is authorized.
