# EngineeringTools — Deterministic AI Engineering Verification Framework

## 1. Project background

We have been experimenting extensively with local LLMs, particularly Qwen4, using OpenCode to perform substantial software engineering assignments.

Our long-term objective is to make locally hosted AI models reliable enough to perform meaningful software development, testing, maintenance and verification, reducing our dependence on commercial AI services and their usage limits.

Our existing development projects include:

- HishaFramework
- Kepler-1007
- ModelWorkflow
- Repair Dashboard
- Various C++, Python, PHP and MariaDB projects

We have established an assignment-based development workflow in which the AI receives an `assignment.md` file containing explicit requirements, authorized scope, implementation instructions, verification procedures and completion criteria.

Although this has improved results, we continue to encounter problems that increasingly detailed prompts have not resolved.

## 2. Problems we are trying to solve

Our local models have repeatedly demonstrated the following weaknesses:

- Declaring assignments complete when mandatory requirements remain unfinished.
- Performing representative testing instead of complete required testing.
- Substituting direct function tests for required CLI integration tests.
- Accepting incorrect exit codes in regression tests.
- Weakening test assertions to make tests pass.
- Failing to verify that test mutations actually occurred.
- Using overly broad diagnostic assertions.
- Missing boundary conditions and later components of composite structures.
- Failing to preserve protected artifacts.
- Incorrectly reporting file checksums.
- Incorrectly reporting source hygiene.
- Losing track of requirements during lengthy assignments.
- Producing completion reports that do not agree with actual evidence.
- Spending excessive time manually managing requirements and verification records.

We recently introduced a global OpenCode skill called `engineering-discipline`, version 1.0, which requires atomic requirement tracking, explicit verification evidence and a mandatory completion gate.

OpenCode successfully discovered and loaded the skill automatically through global AGENTS.md instructions.

However, our first substantial assignment using this skill demonstrated that manual administration is itself a significant burden on local models.

### Experimental results

The Kepler-1007 assignment K1007-003G-3C-2 produced the following results:

| Metric | Result |
|---|---|
| Execution time | 1 hour, 43 minutes, 55 seconds |
| Existing regression tests preserved | 173 |
| New regression tests | 18 |
| Total passing regression tests | 191 |
| Requirements register entries | 179 |
| Actual entries marked VERIFIED | 42 |
| Actual entries marked IMPLEMENTED | 1 |
| Actual entries marked PENDING | 136 |
| Incorrectly reported verified count | 51 |
| Final assignment status | INCOMPLETE |

Independent review also identified three malformed integer type inputs that incorrectly passed structural verification, inadequate regression assertions and unreported trailing whitespace.

The skill improved the model's willingness to report incomplete work, but it did not sufficiently improve implementation correctness, verification completeness or execution efficiency.

## 3. Project objective

Create a standalone, reusable, deterministic engineering verification framework that handles the administrative and mechanical aspects of AI-assisted software engineering assignments.

The guiding principle is:

**The AI should perform engineering work. Deterministic software should verify and record the results.**

We want the local model to spend its available processing time and context on understanding requirements, designing solutions, writing code and developing tests.

We do not want the model repeatedly calculating hashes, maintaining large Markdown tables, counting completed requirements or manually transcribing verification evidence.

The framework must not depend on an LLM to determine whether a deterministic verification check passed.

## 4. Project location and environment

Proposed repository:

`~/git/EngineeringTools/`

Initial development environment:

- Linux
- Python 3
- Git
- OpenCode
- Locally hosted LLMs
- llama.cpp inference servers

Initial development will take place on Nitro5Laptop.

The project must remain independent of HishaFramework and Kepler-1007.

Prefer Python standard-library functionality for the initial implementation. Avoid unnecessary dependencies, Docker, external services and database requirements.

The tool should eventually support projects written in C++, Python, PHP and other languages without requiring language-specific changes to its core verification engine.

## 5. Proposed architecture

The following filenames and architecture are preliminary proposals, not finalized design decisions.

### assignment.md

Human-readable assignment instructions.

Contains:

- Engineering objectives.
- Functional requirements.
- Design constraints.
- Authorized scope.
- Implementation instructions.
- Verification expectations.
- Approval gates.
- Completion criteria.

This remains the primary document used by the engineering agent.

### assignment.json

Machine-readable assignment definition.

Potential contents:

- Assignment identity and version.
- Required repository state.
- Authorized files and directories.
- Protected artifact hashes.
- Required prerequisites.
- Atomic requirement identifiers.
- Verification commands.
- Expected exit codes.
- Required output patterns.
- Forbidden output patterns.
- Execution timeouts.
- Required evidence.
- Verification dependencies.
- Owner approval requirements.

The machine-readable assignment definition must not be silently modified by the engineering agent to make verification pass.

### assignment-check.py

The deterministic verification engine.

Responsible for executing verification procedures, collecting evidence, tracking requirement status and enforcing the completion gate.

### progress.json

Machine-generated assignment state.

Contains actual verification results rather than manually entered claims.

### verification-report.md

Automatically generated human-readable verification report.

The report must be derived from recorded evidence and must agree with the machine-readable progress state.

### Evidence directory

Contains supporting verification artifacts, potentially including:

- Standard output.
- Standard error.
- Exit codes.
- Execution durations.
- File hashes.
- File inventories.
- Repository status.
- Test results.
- Verification timestamps.
- Command arguments.
- Failure diagnostics.

## 6. Functional requirements

### 6.1 Assignment validation

Validate the machine-readable assignment definition before executing any verification commands.

Reject:

- Missing required fields.
- Unknown or unsupported schema versions.
- Duplicate requirement identifiers.
- Invalid expected exit codes.
- Invalid command definitions.
- Invalid paths.
- Invalid dependency references.
- Circular dependencies.
- Ambiguous or contradictory verification definitions.

Fail closed when an assignment cannot be interpreted safely.

### 6.2 Preflight verification

Support deterministic checks for:

- Required repository HEAD.
- Required files and directories.
- Protected file SHA-256 hashes.
- Required executable availability.
- Existing repository modifications.
- Baseline regression tests.
- Required environment conditions.
- Existing output files.
- Required backups.

Preflight failure must prevent dependent verification stages from being considered successful.

### 6.3 Artifact preservation

Capture the initial state of protected artifacts and compare their final state against the baseline.

Support:

- SHA-256 checksums.
- File sizes.
- File existence.
- File modification times where required.
- Directory inventories.
- Existing generated artifacts.
- Python bytecode caches.
- Build directories where applicable.

Do not automatically delete, restore or modify protected files.

### 6.4 Scope verification

Determine whether the engineering agent modified files outside its authorized scope.

Support repositories that already contain legitimate modified and untracked files.

A clean Git working tree must not be a universal requirement.

The objective is to detect unauthorized changes relative to the initial state, not to require an artificially clean repository.

Git status alone is insufficient because a file that was already modified before the assignment can be modified again without changing its status category.

The framework must account for this limitation.

### 6.5 Command execution

Execute explicitly defined verification commands and capture:

- Exact argument list.
- Working directory.
- Exit code.
- Standard output.
- Standard error.
- Execution duration.
- Timeout status.
- Execution errors.

Support positive and negative tests.

A negative test that expects exit code 1 must not pass merely because the command returned some nonzero exit code.

Prefer structured argument arrays over arbitrary shell command strings.

Provide appropriate process termination and timeout handling.

### 6.6 Output verification

Support deterministic assertions against command output, including:

- Required literal strings.
- Forbidden literal strings.
- Required regular expressions.
- Forbidden regular expressions.
- Exact exit codes.
- Separate stdout and stderr assertions.
- Required success markers.
- Forbidden success markers for negative tests.
- Forbidden unexpected tracebacks.

Assertions must be evaluated by the verification engine rather than interpreted by an LLM.

### 6.7 Regression test integration

Support existing project test frameworks without replacing them.

Initial integration targets should include:

- Python unittest.
- CTest.
- Standalone executable tests.
- CLI integration tests.
- Project-specific verification scripts.

The framework must distinguish between successful test execution and sufficient requirement coverage.

Passing 191 tests does not automatically mean that all assignment requirements are satisfied.

### 6.8 Red/green regression verification

Eventually support verification that:

1. A regression test fails against the original implementation for the expected reason.
2. The same regression test passes against the corrected implementation.
3. The regression test has not been weakened or modified between those verification stages.

This is particularly important when correcting defects discovered during independent review.

The design must consider how to accomplish this without modifying protected source files or relying on unsafe repository resets.

### 6.9 Requirement tracking

Every independently verifiable requirement must have a stable identifier.

Potential requirement states:

- PENDING
- IMPLEMENTED
- VERIFIED
- FAILED
- BLOCKED
- OWNER-WAIVED

The verification engine must derive VERIFIED status from successful verification evidence.

The engineering agent must not be able to mark a failed or unexecuted deterministic check as VERIFIED through a simple status update.

Requirement counts and completion percentages must be calculated automatically.

Manual review requirements must remain distinguishable from automated verification requirements.

### 6.10 Completion gate

An assignment cannot be considered mechanically complete unless:

- All mandatory automated checks pass.
- All required evidence exists.
- All required protected artifacts remain unchanged.
- No unauthorized modifications are detected.
- No mandatory requirements remain pending, failed or blocked.
- Any required waivers are explicitly authorized by the owner.
- Any required manual review or approval gates are satisfied.

Mechanical completion must remain distinct from independent engineering acceptance.

The tool must never claim that successful automated verification proves that an implementation is universally correct.

### 6.11 Reporting

Generate reports directly from recorded verification results.

Reports should include:

- Assignment identity.
- Overall verification status.
- Requirement counts.
- Individual requirement results.
- Executed verification commands.
- Expected and actual exit codes.
- Failed assertions.
- Execution durations.
- Protected artifact verification.
- Unauthorized changes.
- Missing evidence.
- Outstanding manual review requirements.
- Owner waivers.

Reports must not contain fabricated or manually estimated results.

Do not attempt to embed a report's own final checksum inside that same report.

### 6.12 Source hygiene

Provide configurable checks for:

- Trailing whitespace.
- Missing final newlines.
- Unexpected generated files.
- Unauthorized cache changes.
- Git diff whitespace violations.

Allow existing known violations to be recorded and distinguished from newly introduced violations.

## 7. Security and trust boundaries

The verification framework must be designed with the understanding that engineering agents can make mistakes and may unintentionally weaken their own verification environment.

Important principles:

- The engineering agent should not control its own acceptance criteria.
- Assignment definitions should be owner-controlled.
- Verification evidence should be protected from accidental modification.
- Existing verification results must not remain valid after relevant artifacts change.
- Commands must not receive unnecessary privileges.
- No automatic sudo execution.
- No automatic credential discovery.
- No automatic network access.
- No automatic database modifications.
- No automatic Git commits, pushes, resets or cleanup.
- Prevent path traversal and unsafe handling of symbolic links where relevant.
- Avoid capturing secrets in logs.
- Treat assignment files containing executable commands as trusted configuration requiring appropriate owner authorization.

A verification tool running under the same operating-system account as the engineering agent cannot provide a complete security boundary against deliberate tampering.

The design must explicitly acknowledge this limitation and distinguish accidental-change detection from actual operating-system-level isolation.

## 8. OpenCode integration

The framework should eventually integrate with our existing OpenCode workflow.

The intended process is:

1. The owner prepares an assignment and machine-readable verification definition.
2. The engineering agent loads the applicable instructions.
3. The verification tool performs preflight checks.
4. The engineering agent performs authorized implementation work.
5. The verification tool executes relevant checks during development.
6. The engineering agent uses failed verification results to correct its implementation.
7. The verification tool executes the final completion gate.
8. The owner independently reviews and accepts the assignment.

We currently have an engineering-discipline v1.0 skill installed globally.

Once the verification framework is operational, we should develop a simplified version of that skill that delegates mechanical verification and progress tracking to EngineeringTools.

Do not require MCP integration for the initial version. A reliable CLI should be developed first.

MCP integration, OpenCode custom tools and other interfaces can be evaluated later.

## 9. Initial development strategy

Do not attempt to implement every proposed feature in the first release.

Develop the project incrementally using small, independently verifiable assignments.

### Phase 0 — Requirements and architecture

Establish:

- Project requirements.
- Trust model.
- Assignment definition format.
- Verification lifecycle.
- Requirement state model.
- Evidence storage format.
- CLI interface.
- Exit-code contract.
- Repository structure.
- Testing strategy.
- Initial release scope.

Obtain owner approval before implementation.

### Phase 1 — Minimum viable verification engine

Implement a small deterministic CLI capable of:

- Loading and validating an assignment definition.
- Executing structured verification commands.
- Enforcing exact exit codes.
- Checking required and forbidden output.
- Applying timeouts.
- Recording execution evidence.
- Automatically generating requirement status.
- Producing a verification summary.
- Returning a deterministic overall result.

Use small synthetic assignments to verify behavior.

### Phase 2 — Artifact and scope verification

Add:

- Protected artifact hashes.
- Preflight snapshots.
- Authorized scope checking.
- Existing dirty repository support.
- Source hygiene checks.
- Evidence invalidation after relevant changes.

### Phase 3 — Assignment lifecycle

Add:

- Preflight and final verification stages.
- Persistent progress state.
- Requirement dependencies.
- Manual review gates.
- Owner-authorized waivers.
- Generated Markdown reports.
- Completion gate enforcement.

### Phase 4 — Advanced regression verification

Add:

- Red/green verification.
- Isolated fixture execution.
- Test artifact preservation.
- Verification of mutation preconditions where supported by project-specific checks.
- Additional test framework integrations.

### Phase 5 — OpenCode integration

Develop a simplified engineering skill and agent instructions.

Evaluate whether the framework reduces:

- Context consumption.
- Execution time.
- Incorrect completion claims.
- Missing verification evidence.
- Unauthorized modifications.
- Repeated correction assignments.

## 10. First real-world acceptance project

Once the initial framework is sufficiently mature, use Kepler-1007 assignment K1007-003G-3C-2 as a real-world acceptance case.

That assignment remains incomplete.

The accepted portions include the ASCII timestamp correction and preservation of the original 173 regression tests.

Outstanding work includes:

- Correct full-token integer type normalization.
- Additional malformed integer type regression cases.
- Correct missing and extra column structural comparison tests.
- Remaining index comparison tests.
- Remaining foreign key comparison tests.
- Complete ledger regression coverage.
- Outstanding input-validation regression coverage.

Kepler-1007 development should remain suspended at its current checkpoint while EngineeringTools is developed.

Do not modify Kepler-1007 as part of the initial EngineeringTools development.

## 11. Development standards

Use the assignment-based engineering workflow we have established in our other projects.

Maintain appropriate project documentation, potentially including:

- README.md
- PROJECT.md
- ARCHITECTURE.md
- CODEPLAN.md
- PROGRESS.md
- TODO.md
- AGENTS.md
- assignments/

Use versioned, narrowly scoped development assignments.

Each assignment should include explicit requirements, authorized scope, verification criteria and an independent owner review checkpoint.

Avoid unnecessarily large assignments that overwhelm local models.

Where practical, develop deterministic verification scripts before assigning complex implementation work to local models.

The framework should eventually be capable of verifying its own development assignments.

## 12. Starting instructions for this conversation

We are starting EngineeringTools as a new standalone side project.

Do not immediately generate the entire implementation.

First, review this project brief, identify architectural weaknesses or missing requirements, and propose a practical initial architecture and minimum viable release.

Pay particular attention to avoiding unnecessary complexity. We are building this tool to reduce the workload imposed on local engineering agents, not to create another administrative system that requires extensive manual maintenance.

We should work through the architecture and design decisions together before creating the repository structure and first implementation assignment.

The ultimate measure of success is whether this framework makes our existing local AI models more effective and reliable at real software engineering work.
