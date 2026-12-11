# ET-000 — EngineeringTools Project Foundation

**Version:** 1.0
**Phase:** 0 — Requirements and architecture
**Target release:** 0.1.0
**Engineering agent:** Big Pickle or GPT-6 Luna via OpenCode
**Target repository:** `~/git/EngineeringTools`
**Status:** Authorized for design and documentation only

## 1. Objective

Establish the project foundation and produce an implementation-ready architecture for a standalone deterministic engineering verification framework. EngineeringTools exists to reduce administrative work imposed on engineering agents, not to create another manually maintained administrative system.

The AI performs engineering work. Deterministic software verifies and records the results. Owner acceptance remains independent of mechanical verification.

Read `assignments/ET-000/project-brief.md` before proceeding. This is the original project brief; the decisions and narrower scope in this assignment take precedence where they differ.

## 2. Authorized scope

Create or edit only the following repository files:

- README.md, PROJECT.md, ARCHITECTURE.md, CODEPLAN.md, PROGRESS.md, TODO.md, AGENTS.md, .gitignore
- assignments/ET-000/assignment-progress.md
- assignments/ET-000/design-review.md
- assignments/ET-000/verification-contract-draft.json (illustrative contract, not an executable authorization)

Do not edit this assignment or the original project brief. Do not create implementation modules, executable verification scripts, packaging configuration or tests in this assignment. Do not modify global OpenCode configuration, other repositories, system configuration or installed software. Do not use sudo, network access, install dependencies, commit, push, reset or clean Git. Do not modify Kepler-1007 or HishaFramework. Report unexpected existing files and preserve them. Owner review is required before expanding scope.

## 3. Working architectural decisions

- Standalone Linux-first Python package; proposed minimum Python 3.10, standard-library-only runtime, unittest tests and `engtools` CLI. Verify local Python and Git availability without installing anything. Identify packaging/build dependencies separately from runtime dependencies.
- Human-readable assignment.md plus owner-controlled, versioned assignment.json verification contract. Avoid duplicating engineering prose; stable requirement IDs link the documents.
- Requirements and checks are separate entities; many-to-many mapping, each check executed once per run. All listed requirements and checks mandatory in v0.1.0. Reject empty or vacuous contracts and requirements without checks.
- Strict schema validation before any command runs. Reject duplicate JSON keys, unknown fields, unsupported versions, incorrect types (including booleans masquerading as integers), non-finite numbers, duplicate IDs, invalid references, unsafe paths, invalid regex and contradictory definitions where mechanically detectable.
- Structured argv, no implicit shell. Exact expected exit codes, separate stdout/stderr literal and regex assertions, timeouts and execution error handling. A timeout or launch error never passes an expected-exit assertion.
- Unique evidence directory per run; assignment snapshot and hash, command arguments, working directory, output, duration, exit status, assertions and requirement results. Reports derive from recorded results. No agent-set VERIFIED status. No report self-checksum.
- Initial CLI: validate, verify, report. Proposed exit codes: 0 success, 1 check failure, 2 invalid invocation/contract, 3 engine/evidence error, 4 reserved for blocked prerequisites. Distinguish subprocess exit codes from CLI exit codes.
- No persistent progress database, incremental cache, MCP, Docker, web service or plugin system in v0.1.0. Re-run all mandatory checks for a fresh verification result.
- A successful v0.1.0 run means the declared checks passed at execution time, not that an entire assignment is accepted or current forever. Full lifecycle completion gates are later work.

## 4. Required design work

### ET000-R01 — Project boundaries and trust model
Document the owner, agent, verifier and independent reviewer responsibilities. Explain same-account tampering limitations, owner authorization of executable contracts, why argv alone does not sandbox a subprocess, and why passing tests does not prove adequate coverage. Distinguish accidental-change detection from actual OS isolation. Do not promise restrictions that are not enforced.

### ET000-R02 — Assignment schema
Specify every v1 field, type, required/default behavior, bounds, ID grammar, unknown-field policy, reference integrity and validation errors. Define exit-code range, timeout bounds, regex semantics, encoding, empty assertions and exact matching behavior. Address duplicate keys at every nesting level. Provide a small valid illustrative contract with positive and negative CLI checks and shared-check mapping. Define how the owner selects the target root independently of the contract, how cwd is resolved, and how traversal/symlinks are handled. Do not imply path validation confines arbitrary child processes.

### ET000-R03 — Command runner
Specify process launch, stdin, environment inheritance or allowlisting, executable resolution, stdout/stderr capture, byte limits, decoding, timeout, signal termination and child-process cleanup on Linux. Address descendants holding pipes open, output floods, interruption and launch errors. State limits and fail-closed behavior; do not silently truncate evidence and pass. Avoid logging secrets; acknowledge arbitrary commands can emit them. Prefer simple bounded behavior over complex infrastructure.

### ET000-R04 — Results and evidence
Define check outcomes and requirement aggregation, including pending/unexecuted and error cases. Specify overall outcome precedence, evidence format/version, unique run IDs, incomplete run handling, atomic publication of final results, evidence write failures, safe paths and report validation. Define how report treats historical evidence and missing/corrupt files. Explain how an owner-approved contract digest may be checked, and why a digest recorded by the same account is not authentication. Address changes during a run and explicitly defer comprehensive source fingerprinting to later releases.

### ET000-R05 — CLI contract
Document exact proposed syntax for validate, verify and report, target root and evidence location selection, output behavior, error messages and exit codes for each command. A report of a failed historical run must not be confused with a successful verification. Define the policy explicitly. Prefer evidence outside the target source tree or clearly excluded owner-designated storage. No implicit command execution by validate or report.

### ET000-R06 — Repository integrity and lifecycle roadmap
Describe later support for baseline snapshots, protected artifact hashes, dirty repository changes, untracked/ignored files, symlinks, source hygiene, verification-generated changes, stale evidence, preflight, manual approvals, waivers, dependencies and red/green testing. Do not implement these in ET-000 or require them for v0.1.0. Avoid unsafe Git resets and automatic cleanup. Explain how protected tests and independently reviewed assertions mitigate weak regression tests.

### ET000-R07 — Implementation and acceptance plan
Propose package/module boundaries, data flow and a narrowly scoped implementation sequence: ET-001 schema/validation/runner; ET-002 assertions/aggregation/evidence/CLI; ET-003 repository integrity; ET-004 lifecycle; ET-005 advanced regression verification; ET-006 OpenCode integration; ET-007 real-world acceptance. Identify dependencies, acceptance gates and deferred work. Use synthetic fixtures and both unit and actual CLI integration tests. Include negative tests for malformed JSON, duplicate keys/IDs, wrong types, unknown references, unsafe cwd, invalid regex, exact nonzero exit mismatch, wrong stream, missing/forbidden output, timeout, child cleanup, output limits, missing executable, interrupted run, evidence failure and corrupted evidence. Verify shared checks run once and all required checks must pass. Specify independent review and self-verification using a previously accepted verifier rather than circularly trusting the implementation under test.

### ET000-R08 — Documentation and agent workflow
README: purpose, current design-only status, proposed usage. PROJECT: goals, boundaries and success metrics. ARCHITECTURE: normative proposed design. CODEPLAN: implementation and test sequence. PROGRESS: factual checkpoint. TODO: deferred work and unresolved decisions. AGENTS: concise project-specific instructions, scope restrictions and owner review gates. Avoid duplicating entire documents. Preserve the assignment-progress.md continuity workflow; record engineering decisions and outstanding work, not a large manually maintained verification register.

## 5. Development procedure

1. Inspect repository state and local Python/Git versions; record actual findings. Read the assignment and project brief. Stop on unexpected scope conflicts.
2. Produce the architecture and schema proposal. Identify unresolved design choices, tradeoffs and assumptions rather than silently deciding material issues.
3. Write the project documentation and illustrative JSON contract. Keep proposed versus implemented functionality explicit.
4. Review documents against each other and the requirements above. Validate illustrative JSON syntax with Python standard library; this is not proof of future schema validation. Check changed-file scope, protected input hashes, trailing whitespace and final newlines. Account for untracked files when checking hygiene. Record actual commands and outcomes, not estimates.
5. Write design-review.md with requirement-by-requirement evidence references, open questions, deviations, risks, actual verification results and recommended ET-001 boundaries. Keep this concise. No fabricated test results or claims that an engine exists.
6. Stop at OWNER REVIEW REQUIRED. Do not begin ET-001.

## 6. Completion criteria

All authorized documentation exists, is internally consistent, and addresses R01–R08. Illustrative JSON parses successfully. No implementation or unauthorized modifications exist. Original assignment and brief remain unchanged. New documentation has no trailing whitespace or missing final newlines. Any incomplete work or unresolved material design choice is explicitly identified. Completion means ready for owner design review, not architecture approval or software release.

## 7. Review deliverable

Report the repository path, local tool versions, changed files, verification commands/results, outstanding decisions and path to design-review.md. Do not create an archive inside the repository; the owner will package the review externally. Do not commit. Wait for owner authorization.
