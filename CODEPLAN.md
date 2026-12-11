# Implementation and Acceptance Plan

This plan records the staged implementation strategy originally proposed before
ET-001. ET-001 and ET-002 have since been separately authorized; the ET-002 MVP
is implemented and awaits owner review. No later assignment is authorized here.

## Package boundaries

Proposed source layout:

```text
src/engtools/
  __init__.py
  __main__.py       # python -m engtools
  cli.py            # argument parsing, command dispatch, exit mapping
  contract.py       # strict JSON parsing, schema and reference validation
  paths.py          # root/cwd/evidence path rules
  runner.py         # bounded Linux subprocess lifecycle
  assertions.py     # exact exit and stdout/stderr assertion evaluation
  results.py        # outcomes and requirement/run aggregation
  evidence.py       # versioned records, staging and integrity checks
  reporting.py      # historical evidence validation/rendering
tests/
  ...
```

Keep data structures and module interfaces small. `cli` coordinates; schema parsing must finish before runner calls; runner returns raw execution observations; assertions evaluate observations; aggregation derives statuses; evidence serializes those results; reporting validates evidence independently. Avoid plugin abstractions, databases, async frameworks and a generic policy engine.

## Data flow

`argv -> CLI parse -> root/evidence resolution -> raw contract read/hash -> strict JSON and schema validation -> optional owner digest comparison -> cwd validation -> unique staging run -> sequential check execution -> per-stream bounded capture -> assertion result -> derived check/requirement/run outcomes -> contract recheck -> evidence manifest and atomic publication -> concise CLI summary`.

On any contract validation failure, no command launches. On interruption or engine/evidence failure, unstarted checks remain NOT_RUN and the run cannot be green. `report` uses a separate path: validate run ID and evidence structure/digests, derive-check aggregate consistency, then render the historical outcome without executing anything.

## Assignment sequence and gates

| Assignment | Scope and acceptance gate |
|---|---|
| **ET-001** | Strict JSON parser/schema, path validation, Linux runner, exact exit handling and bounded timeout/output/cleanup. Permanent unit and actual subprocess integration tests. No CLI, assertion evaluation or evidence orchestration. Independent review before ET-002. |
| **ET-002** | Implemented: stream assertions, check/requirement/run aggregation, evidence format and atomic publication, `validate`/`verify`/`report`, runnable quickstart, and permanent unit/actual CLI tests. Owner review of this evidence is the current checkpoint. |
| **ET-003** | Repository integrity: initial/final inventories, protected artifact hashes, dirty and untracked/ignored state, hygiene and verification-generated changes. Do not reset, restore or auto-clean. |
| **ET-004** | Assignment lifecycle: preflight/final gates, explicit prerequisites, manual owner review, approved waivers, dependencies and generated lifecycle reports. |
| **ET-005** | Advanced regression verification, isolated fixtures and red/green evidence without unsafe repository resets; additional test framework adapters only where demonstrated necessary. |
| **ET-006** | OpenCode instructions/skill workflow integration, keeping mechanical verification delegated to the CLI. MCP remains optional and later than a reliable CLI. |
| **ET-007** | Owner-approved real-world acceptance using Kepler-1007 K1007-003G-3C-2 only after maturity and separate authorization. Kepler-1007 remains untouched until then. |

Each assignment must state authorized files, immutable inputs, exact verification, acceptance criteria, reviewer and stop point. Do not let a later assignment silently expand the earlier one.

## ET-001/002 verification strategy

Use temporary synthetic fixture directories and child programs under explicit
timeouts. Keep fixture behavior deterministic; capture stdout/stderr separately;
assert actual process state and exit outcomes as appropriate. ET-001 unit tests
verify parser/schema/path behavior; permanent subprocess integration tests
exercise the actual bounded runner, child cleanup, output limits, and no-launch
behavior. ET-002 adds actual CLI tests for command syntax, exit codes, evidence
publication, and historical report semantics. Passing helper-function tests is
not a substitute for subprocess evidence.

Required negative cases include:

- malformed JSON, invalid UTF-8, duplicate keys at nested levels, duplicate requirement/check/mapping IDs, unknown fields and unsupported schema;
- wrong field types, bool-as-int, non-finite numbers, bounds, empty/vacuous contract, uncovered requirement, orphan check, unknown references;
- unsafe cwd, traversal, absolute cwd and symlink components; invalid regex;
- exact nonzero exit mismatch, wrong expected exit despite another nonzero result, assertion on wrong stream, missing required output, forbidden output present;
- timeout, process-group descendant cleanup, descendants holding pipes open, stdout and stderr output limits, missing executable, invalid UTF-8;
- interrupted run, unstarted checks remaining NOT_RUN, evidence write/publication failure;
- corrupted/missing/unsafe historical evidence and incorrect aggregate/hash/size metadata;
- shared check executes once and contributes to all mapped requirements; every mandatory check must pass for overall PASS.

For each mutation or failure fixture, first establish a known-good input, assert the fixture setup selected the intended case, then assert exact CLI status and specific diagnostic/evidence result. Do not make a negative case pass on arbitrary nonzero exit, traceback or unrelated error.

## Independent verification

An independent reviewer checks requirements-to-tests coverage, scope, trust assumptions, evidence integrity and report semantics. Self-verification must not circularly trust the implementation under test: use a previously accepted verifier when available. Until EngineeringTools has one, an independently authored standard-library harness may supply preliminary evidence, but is not equivalent to an accepted verifier and must not be presented as independent acceptance. Clearly label synthetic tests versus owner-run/live acceptance. A test count or green run alone is not sufficient coverage evidence.

## Dependencies and deferred work

Runtime: Python standard library only as proposed. Tests: `unittest`. Packaging/build backend is an implementation-time development dependency and must be documented separately from runtime. No network, system package installation, Docker, database, MCP or external services are required for the initial CLI.

Repository baseline snapshots, protected hashes, dirty/untracked/ignored inventory, symlink policy for whole trees, generated-change detection, stale evidence invalidation, preflight, manual approvals, waivers, dependencies, red/green checks, broader test integrations and OpenCode/MCP integration are deferred to their named assignments.
