# EngineeringTools

EngineeringTools is a Linux-first command-line verifier for owner-authored
engineering assignment contracts. It validates declared checks, runs each
mandatory check once, derives requirement/run outcomes, and publishes
versioned historical evidence. A passing run demonstrates only that the
declared checks passed at their recorded execution time; it is not owner
acceptance or proof of source correctness.

**Status:** the v0.1.0 MVP is implemented for ET-002 and awaits owner review.
No release acceptance is claimed. Python 3.10 is the declared minimum but has
not been tested in this environment (Python 3.14.4).

## Quickstart (no installation)

The runtime uses only the Python standard library. Run the included
[quickstart example](examples/quickstart/README.md) directly from a checkout:

```sh
EVIDENCE_DIR="$(mktemp -d)"
PYTHONPATH=src python3 -m engtools validate \
  --contract examples/quickstart/assignment.json \
  --root examples/quickstart
PYTHONPATH=src python3 -m engtools verify \
  --contract examples/quickstart/assignment.json \
  --root examples/quickstart \
  --evidence-dir "$EVIDENCE_DIR"
```

Save the printed run ID and render that historical run with:

```sh
PYTHONPATH=src python3 -m engtools report \
  --run RUN_ID \
  --evidence-dir "$EVIDENCE_DIR"
```

The same commands are available through the setuptools `engtools` console
entry point after the package is installed in a suitable environment.

## CLI

```text
engtools validate --contract PATH --root PATH [--expected-contract-sha256 HEX]
engtools verify --contract PATH --root PATH --evidence-dir PATH [--expected-contract-sha256 HEX]
engtools report --run RUN_ID --evidence-dir PATH
```

`validate` checks the complete contract and all working directories without
launching commands. `verify` performs that entire preflight before running any
check, captures stdout/stderr separately, evaluates all declared assertions,
and publishes an immutable-by-convention run directory atomically.
`report` validates and renders that saved historical result without running
commands or inspecting the current target source tree.

Exit codes are 0 for valid/pass, 1 for assertion or normal exit mismatch, 2 for
invalid invocation/contract, and 3 for engine, evidence, interruption, or
report-integrity errors. Code 4 is reserved and never emitted by v0.1.
Historical FAIL reports exit 1; valid historical ERROR reports exit 3.

## Trust and evidence sensitivity

Contracts contain executable argument arrays. `shell=False` avoids implicit
shell parsing, but commands are not sandboxed and can access resources
available to the current account. Captured stdout/stderr can include secrets.
Evidence uses restrictive permissions and hashes for accidental corruption
detection, not authentication: same-account users can read or alter contracts,
the verifier, evidence, and accessible files. An expected contract digest is
useful only when supplied from an independently trusted source.

Historical reports establish only that the recorded evidence is internally
consistent and that the recorded assertions match its captured output. They
are not cryptographic authentication, current-source validation, coverage
assessment, or owner acceptance. The verifier does not snapshot source trees or
invalidate evidence after later changes.

## Project documents

- [PROJECT.md](PROJECT.md) — goals and boundaries.
- [ARCHITECTURE.md](ARCHITECTURE.md) — normative v0.1.0 design.
- [CODEPLAN.md](CODEPLAN.md) — implementation and acceptance history.
- [PROGRESS.md](PROGRESS.md) — project checkpoint.
- [TODO.md](TODO.md) — deferred work and decisions for review.
- [AGENTS.md](AGENTS.md) — project scope and workflow.
- [examples/quickstart/README.md](examples/quickstart/README.md) — pass/fail
  demonstration and historical report instructions.
