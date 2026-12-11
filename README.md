# EngineeringTools

EngineeringTools is a proposed standalone, deterministic verification framework for AI-assisted engineering assignments. The AI performs engineering work; the tool is intended to execute declared checks and record their evidence. Mechanical success is not owner acceptance.

**Status: design-only.** ET-000 defines a proposed architecture for release 0.1.0. No package, CLI, schema validator, or verification engine exists yet. The design requires owner review before implementation.

## Proposed first release

The Linux-first Python package is planned to use only the standard library at runtime, support Python 3.10 or later, and expose an `engtools` CLI. An owner-controlled `assignment.json` contract will describe mandatory checks using argument arrays, exact expected exit codes, timeouts, output assertions, and requirement-to-check mappings. Human instructions remain in `assignment.md`; stable requirement IDs link the two documents.

The proposed CLI is:

```text
engtools validate --contract PATH --root PATH [--expected-contract-sha256 HEX]
engtools verify --contract PATH --root PATH --evidence-dir PATH [--expected-contract-sha256 HEX]
engtools report --run RUN_ID --evidence-dir PATH
```

These are design examples, not usable commands. See [ARCHITECTURE.md](ARCHITECTURE.md) for the contract and behavior proposal and [CODEPLAN.md](CODEPLAN.md) for the staged implementation plan.

## Trust and limits

Contracts containing commands are executable owner-authorized configuration. Argument arrays avoid implicit shell interpretation but do not sandbox a child process. A verifier and engineering agent running as the same OS account cannot prevent deliberate tampering. Passing declared checks is evidence only for those checks at their execution time; it does not prove sufficient coverage, overall correctness, or assignment acceptance.

## Project documents

- [PROJECT.md](PROJECT.md) — goals, boundaries, and success measures.
- [ARCHITECTURE.md](ARCHITECTURE.md) — normative proposed v0.1.0 design.
- [CODEPLAN.md](CODEPLAN.md) — implementation sequence and acceptance strategy.
- [PROGRESS.md](PROGRESS.md) — factual project checkpoint.
- [TODO.md](TODO.md) — deferred work and decisions for owner review.
- [AGENTS.md](AGENTS.md) — project scope and agent workflow.

Owner approval is required before ET-001 or any implementation begins.
