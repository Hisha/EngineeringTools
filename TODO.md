# Deferred Work and Open Decisions

## Owner decisions before ET-001

1. Approve or revise the proposed v1 contract field names, limits, ID grammar, Python `re` semantics, and requirement/check aggregation.
2. Approve the runner policy: minimal environment allowlist, 1 MiB per-stream output cap, 0.5-second SIGTERM grace, SIGKILL cleanup, and the residual risk of descendants escaping a process group.
3. Approve the evidence layout, same-filesystem staging-directory rename, permissions, report integrity checks, and historical report exit codes.
4. Decide whether an independently supplied contract digest is sufficient for initial use, or whether contract authorization must be represented through another owner-controlled process. A same-account digest is not authentication.
5. Select an implementation-time packaging/build backend; keep it separate from the standard-library runtime dependency set.
6. Confirm the target-root/evidence-location policy, including whether evidence outside the target tree should be mandatory (the current proposal says yes).
7. Resolve regex resource safety before ET-001: retain Python `re` with trusted owner-authored patterns and accept its unbounded backtracking risk, or constrain/evaluate patterns with a separately bounded mechanism.

These are design proposals, not silently finalized requirements. Any selected policy should be written into ET-001 before implementation.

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
