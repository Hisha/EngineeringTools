# EngineeringTools

EngineeringTools is a proposed standalone, deterministic verification framework for AI-assisted engineering assignments. The AI performs engineering work; the tool is intended to execute declared checks and record their evidence. Mechanical success is not owner acceptance.

**Status: ET-001A corrections verified; owner review required.** ET-000 has
been accepted.
ET-001 implements the contract loader, path validation, and bounded command
runner. It does not provide a CLI, output-assertion evaluation, aggregate
outcomes, or persistent evidence; those remain ET-002 work.

## Proposed first release

The Linux-first Python package declares Python 3.10 or later and uses only the
standard library at runtime. This environment has Python 3.14; Python 3.10
compatibility is not yet verified. Source imports use `PYTHONPATH=src`; the CLI is
deferred until ET-002. An owner-controlled `assignment.json` contract describes
mandatory checks using argument arrays, exact expected exit codes, timeouts,
output assertions, and requirement-to-check mappings. Human instructions remain
in `assignment.md`; stable requirement IDs link the two documents.

The proposed CLI is:

```text
engtools validate --contract PATH --root PATH [--expected-contract-sha256 HEX]
engtools verify --contract PATH --root PATH --evidence-dir PATH [--expected-contract-sha256 HEX]
engtools report --run RUN_ID --evidence-dir PATH
```

These CLI forms remain planned and are not usable in ET-001. See
[ARCHITECTURE.md](ARCHITECTURE.md) for normative behavior and
[CODEPLAN.md](CODEPLAN.md) for the staged implementation plan.

## Trust and limits

Contracts containing commands are executable owner-authorized configuration. Argument arrays avoid implicit shell interpretation but do not sandbox a child process. A verifier and engineering agent running as the same OS account cannot prevent deliberate tampering. Passing declared checks is evidence only for those checks at their execution time; it does not prove sufficient coverage, overall correctness, or assignment acceptance.

## Project documents

- [PROJECT.md](PROJECT.md) — goals, boundaries, and success measures.
- [ARCHITECTURE.md](ARCHITECTURE.md) — normative proposed v0.1.0 design.
- [CODEPLAN.md](CODEPLAN.md) — implementation sequence and acceptance strategy.
- [PROGRESS.md](PROGRESS.md) — factual project checkpoint.
- [TODO.md](TODO.md) — deferred work and decisions for owner review.
- [AGENTS.md](AGENTS.md) — project scope and agent workflow.

Independent review and owner approval are required before ET-002 begins.
