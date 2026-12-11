# ET-000 Design Review Package

**Checkpoint: OWNER REVIEW REQUIRED.** This package is a design/documentation deliverable only. It is not owner approval, implementation, or software acceptance. Do not start ET-001 until the owner has reviewed the open decisions and separately authorized implementation.

## Requirement evidence

| Requirement | Design evidence | Review result |
|---|---|---|
| ET000-R01 — boundaries and trust | `ARCHITECTURE.md` §1; `PROJECT.md` boundaries and acceptance; `README.md` trust note | Addressed. Responsibilities, same-account limits, owner authorization, no-sandbox distinction, and coverage limits are explicit. |
| ET000-R02 — schema | `ARCHITECTURE.md` §§2–3; `verification-contract-draft.json` | Addressed as a proposed exact v1 schema, validation/error policy, path model, and positive/negative illustrative checks with a shared mapping. The example references a placeholder command and is not executable authorization. |
| ET000-R03 — runner | `ARCHITECTURE.md` §4; `TODO.md` | Addressed: argv launch, stdin/environment, executable lookup, bounded streams, decoding, timeout, signals, descendants, interruption, launch errors, secrets, and fail-closed outcomes. Regex resource safety remains open. |
| ET000-R04 — outcomes/evidence | `ARCHITECTURE.md` §5 | Addressed: check/requirement/run aggregation, incomplete runs, unique IDs, versioned artifacts, hashes, atomic publication, contract digest limits, historical validation and source-change deferral. |
| ET000-R05 — CLI | `ARCHITECTURE.md` §§5–6; `README.md` proposed syntax | Addressed: exact proposed syntax, independent root, external evidence location, output behavior, error policy, and CLI exit codes distinct from child exits. Failed historical reports remain visibly failed and return 1. |
| ET000-R06 — integrity/lifecycle roadmap | `CODEPLAN.md` assignment sequence and deferred work; `TODO.md` | Addressed as later work, including baselines, protected hashes, dirty/untracked/ignored files, symlinks, hygiene, generated changes, stale evidence, preflight, approvals, waivers, dependencies and red/green. No unsafe reset or automatic cleanup is proposed. |
| ET000-R07 — implementation/acceptance | `CODEPLAN.md` | Addressed: package boundaries, data flow, ET-001 through ET-007 gates, synthetic/unit/actual-CLI tests, named negative cases, shared-check behavior, independent review, and non-circular self-verification caveat. |
| ET000-R08 — docs/workflow | `README.md`, `PROJECT.md`, `ARCHITECTURE.md`, `CODEPLAN.md`, `PROGRESS.md`, `TODO.md`, `AGENTS.md`, `assignments/ET-000/assignment-progress.md` | Addressed. Proposed versus implemented state is explicit; progress is concise and records decisions/evidence rather than a large verification ledger. |

These are author-side design/documentation checks, not independent review of an implementation. No verifier exists in this repository.

## Owner decisions before ET-001

1. Approve or revise the schema vocabulary, bounds, ID rules, assertion semantics, direct contradiction checks, and aggregation.
2. Resolve regex resource safety: Python `re` has no execution timeout and pathological backtracking can consume unbounded time; choose to accept trusted owner-authored regexes or require a constrained/bounded approach.
3. Approve the runner policy: minimal environment allowlist; 1 MiB per stream; process-group termination with 0.5-second SIGTERM grace; and documented escaped-descendant limits.
4. Approve evidence publication, permissions, report integrity policy, and historical report exit codes.
5. Decide how owner authorization of a contract is established. An independently supplied digest detects byte changes only when its expected value is trusted separately; a same-account digest does not authenticate.
6. Confirm evidence must be outside the target tree and selected directory must already exist.
7. Select an implementation-time packaging backend separately from runtime dependencies.

## Risks and limitations

- The runner is not a sandbox. Child commands inherit the current account's authority and can access resources outside the selected root.
- Same-account users can modify the verifier, contract and evidence; hashes/permissions primarily detect accidental change.
- A process can escape its process group. Output and wall-clock limits do not provide general CPU, memory, filesystem or network isolation.
- Command output may contain secrets; evidence must be treated as sensitive, and reliable automatic redaction is not promised.
- Source files can change during or after a run. Comprehensive source fingerprints and stale-evidence invalidation are deferred.
- Check coverage and assertion quality remain owner/reviewer responsibilities; a green run does not prove assignment completeness or correctness.
- The illustrative contract's `tools/demo.py` is intentionally a placeholder; no such verifier or fixture is provided by ET-000.

## Deviations

No authorized-scope deviation is intended. No implementation modules, packaging configuration, executable verification code, or tests were created. The two supplied assignment inputs remain protected. The design leaves regex execution resource safety as an explicit owner decision instead of implying a standard-library timeout that does not exist.

## Verification performed

- `python3 --version` → `Python 3.14.4`.
- `git --version` → `git version 2.53.0`.
- `git rev-parse HEAD` → failed because the repository has no commit/HEAD (unborn `master`); no baseline commit was available.
- Initial `git status --short --untracked-files=all --ignored` → only the supplied assignment and project brief were present; no ignored files were reported.
- `sha256sum assignments/ET-000/assignment.md assignments/ET-000/project-brief.md` → initial hashes recorded in `assignment-progress.md`; repeated after drafting and unchanged.
- Python standard-library JSON parse and proposed-shape/reference check for `verification-contract-draft.json` → passed. This checks the illustrative file only; it is not schema-engine verification.
- `timeout --kill-after=5s 60s python3 - <<'PY' ...` → no trailing whitespace or missing final newline in all 11 authorized documentation files.
- `git diff --check` → exit 0; this does not inspect untracked files, which were covered by the explicit Python hygiene check.
- Final `git status --short --untracked-files=all --ignored` → only the 11 authorized new documentation files and two supplied assignment inputs; no ignored or unexpected files.
- No build or software test suite was run or expected: ET-000 is design-only and no implementation/tests may be added.

## Recommended ET-001 boundary

Implement only strict contract parsing/schema validation, root/cwd handling, and a bounded Linux subprocess runner. First obtain owner decisions above, particularly regex safety and executable-contract authorization. Add standard-library unit tests plus actual CLI subprocess fixtures under explicit timeouts; establish no-command-launch behavior on invalid contracts, exact exit semantics, cleanup/output bounds, and diagnostic evidence. Keep assertions, aggregation, evidence/report generation and CLI end-to-end work in ET-002 unless the owner explicitly revises the staged plan. Require independent review before continuing.

## Owner checkpoint

**OWNER REVIEW REQUIRED — STOP HERE.** No ET-001 work is authorized by this package.
