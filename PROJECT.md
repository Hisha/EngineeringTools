# EngineeringTools Project

## Purpose

EngineeringTools is a standalone framework for reducing the manual administrative work imposed on engineering agents. The agent should spend its effort understanding requirements, designing and implementing changes, and developing tests. Deterministic software should execute explicitly declared checks, preserve their evidence, and derive mechanical outcomes.

The framework does not use an LLM to decide whether a deterministic check passed. It also does not replace engineering judgment or independent owner acceptance.

## Goals for release 0.1.0

- Load an owner-controlled, versioned JSON verification contract alongside human-readable assignment instructions.
- Strictly validate the complete contract before running any child command.
- Execute mandatory checks using explicit argv, bounded timeouts and exact exit-code comparisons.
- Assert separately against stdout and stderr.
- Run a shared check once even when it covers multiple requirements.
- Save a unique, inspectable evidence record and derive check, requirement and run outcomes from it.
- Provide `validate`, `verify` and historical `report` CLI operations with stable documented exit codes.
- Keep runtime dependencies to the Python standard library and target Linux first.

## Boundaries

Release 0.1.0 is a fresh, one-shot verification run. All requirements and checks in the contract are mandatory. It does not maintain a progress database, cache results, decide whether requirements are adequately covered, fingerprint all source files, or declare an assignment accepted. The owner selects the target root independently of the contract.

Commands are trusted executable configuration. `shell=False`, path checks and an output limit are useful controls, not a sandbox. A process running as the agent's OS user can read or alter anything that user can access. Same-account evidence and hashes detect some accidental changes but are not authentication or protection against a deliberate attacker.

The initial release has no MCP, Docker, web service, plugin, database, automatic network, privilege elevation, credential discovery, Git write operation, or cleanup/restore feature. It is independent of Kepler-1007 and HishaFramework.

## Success measures

Evaluate the project against actual assignment work, not feature count:

- Fewer manual progress/evidence transcription tasks.
- Fewer unsupported completion claims and missed mandatory checks.
- Correct distinction between check failure, invalid input, engine/evidence error, and blocked prerequisite.
- No loss or silent truncation of verification evidence.
- Useful operation across C++, Python, PHP, and other projects without language-specific core changes.
- Acceptable context use and elapsed time compared with the current workflow.

Passing tests alone is not a success measure unless the tests exercise the declared requirements and the owner judges the workflow useful.

## Acceptance boundary

A green v0.1.0 run means only that every declared mandatory check passed under its recorded conditions at that time. It does not establish test adequacy, source stability, security isolation, universal correctness, or independent acceptance. The owner reviews the assignment and evidence separately.

## Current implementation checkpoint

ET-000 is accepted. ET-001's strict contract loader, path validation, and
bounded Linux command runner have permanent unit and subprocess-integration
tests. ET-001A's focused timeout, evidence-root, pipe-error, lifecycle, and
test-reliability corrections are implemented and verified; owner review is
pending. There is no CLI or end-to-end verification workflow until ET-002.
Python 3.10 compatibility remains unverified unless a Python 3.10 runtime is
explicitly used.
