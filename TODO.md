# Deferred Work and Open Decisions

## Decisions incorporated by ET-001

The owner-approved ET-001 amendments are normative in `ARCHITECTURE.md`:
Python >=3.10, setuptools, standard-library runtime, exact schema limits and
identifier grammar, 4 MiB default per-stream output cap, 256 MiB aggregate
ET-002 output cap, trusted compiled Python regexes evaluated in a bounded
ET-002 worker, environment allowlist/PATH fallback, raw contract recheck,
existing nonoverlapping evidence root, and v1 historical outcome rules.

## Deferred beyond v0.1.0

- Full source/tree snapshotting and concurrent-change detection; baseline snapshots; protected artifact hashes.
- Dirty, untracked and ignored file inventory; whole-tree symlink handling; scope and source-hygiene checks.
- Detection of verification-generated changes, stale-evidence invalidation, and result freshness after source changes.
- General preflight/prerequisite handling, lifecycle state, manual approvals, owner waivers, dependencies and persistent progress.
- Secure isolation of child processes, network/filesystem restrictions, reliable secret redaction, and protection from deliberate same-account tampering.
- Resource controls beyond execution timeout and captured-output limits.
- Red/green regression workflow, fixture isolation, additional test framework integrations and independent acceptance automation.
- MCP, OpenCode tools/skill, web service, plugins, database, Docker, or language-specific adapters.
- Real-world Kepler-1007 acceptance, requiring a later assignment and owner authorization. ET-000 must not modify Kepler-1007 or HishaFramework.

## Known limitations to retain in documentation

- Passing checks cannot prove coverage or correctness beyond their assertions.
- A process group is practical cleanup, not containment; a descendant can escape it.
- Evidence permissions and hashes do not authenticate data against the same OS account.
- Commands and their output may expose secrets.
- Target files may change during or after a run; comprehensive source fingerprinting is later work.

## ET-002 implementation work

- Add CLI entry point and `validate`, `verify`, and historical `report`.
- Add bounded regex assertion evaluation, output assertion semantics, outcome
  aggregation, and 256 MiB per-run aggregate capture budget.
- Add evidence schemas, raw artifacts, integrity checks, contract recheck just
  before publication, and atomic publication.
- Reject BLOCKED/code 4 in v1 historical evidence; recompute assertions and
  aggregate outcomes from evidence. An unexplained NOT_RUN is ERROR, never PASS.
- Implement actual CLI subprocess acceptance tests; obtain independent review
  and owner authorization before starting.
