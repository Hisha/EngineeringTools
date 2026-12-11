# EngineeringTools Architecture — v0.1.0

**Status:** normative architecture accepted for ET-001, including the amendments in `assignments/ET-001/assignment.md`. ET-001A's focused core corrections and regressions are implemented; owner review remains pending. ET-001 implements only the contract loader, path validation, and bounded command runner. CLI orchestration, assertion evaluation, aggregate outcomes, persistent evidence, and reporting remain later work; examples describing those features are proposals, not implemented behavior.

## 1. Actors and trust boundaries

- **Owner:** writes human assignment instructions, selects the target root and evidence location, authors/approves the executable contract, supplies any expected contract digest, and performs independent acceptance.
- **Engineering agent:** performs work within the authorized assignment. It must not silently change owner acceptance criteria or claim a status that evidence does not establish.
- **Verifier:** validates the whole contract, launches declared checks, records results, and derives machine outcomes. It does not judge design quality or requirement coverage.
- **Independent reviewer:** evaluates adequacy, correctness, and acceptance independently of the mechanical result.

The contract may launch arbitrary programs. `shell=False` prevents implicit shell parsing of argv; it does not restrict filesystem access, syscalls, network access, subprocess creation, or changes the child can make under the current account. The proposed runner is not an OS sandbox. Same-account users can alter the verifier, contract, evidence, and files accessible to that account. Hash comparison detects changed bytes relative to a separately trusted digest; a digest stored or changed by the same account is not authentication. Evidence permissions and atomic publication reduce accidental damage, not deliberate tampering.

Declared checks can be incomplete or weak. A green run proves only that the declared checks passed at their recorded execution time; it does not prove coverage, source correctness, or owner acceptance.

## 2. Inputs, root selection and paths

The human-readable `assignment.md` remains authoritative for engineering prose. The owner maintains a separate `assignment.json` contract. Stable requirement IDs link the documents; prose is not copied into the contract beyond concise requirement descriptions.

The owner supplies the target root independently; the contract cannot choose or override it. Canonicalize the selected existing directory and require a directory. `cwd` in each check is a POSIX-style relative path under that root; only the exact path `.` means the root. Reject absolute paths, `..`, empty path components, NUL/control characters, symlink components, and `.` components inside a longer path. Resolve and verify containment immediately before launch. This is path hygiene, not confinement: a child command can use other paths and races remain possible.

Contract paths must not be followed through a final-component symlink or special file. Open without blocking on special files, verify the opened descriptor is regular, and read at most 4 MiB plus one byte so file growth cannot cause an unbounded read. Hash the exact raw bytes read once. The loaded contract preserves those bytes and digest; an optional expected digest must be exactly 64 ASCII hexadecimal characters and is compared against the raw-byte SHA-256. A public recheck helper reads the path again under the same bound and rejects any byte/digest change.

ET-002 requires an explicitly selected, existing evidence directory, rejects final-component symlinks (including trailing-slash spellings), non-directories, and overlap with the target root in either direction, and does not create parent directories. ET-001 does not create evidence. These checks reduce accidental path mistakes; they do not defend against same-account races.

## 3. Contract format and schema v1

The UTF-8 JSON document has exactly the following top-level fields:

| Field | Type and rule |
|---|---|
| `schema_version` | Required string exactly `"1.0"`. Any other value is unsupported. |
| `assignment_id` | Required stable identifier matching the full ASCII token `[A-Z][A-Z0-9_-]{0,63}`. |
| `assignment_version` | Required non-empty string, at most 64 characters. |
| `title` | Required non-empty string, at most 200 characters. |
| `requirements` | Required array of 1–10,000 requirement objects. |
| `checks` | Required array of 1–10,000 check objects. |
| `mappings` | Required array of 1–100,000 requirement/check mapping objects. |

All fields are required; there are no defaults. Unknown fields are errors at every object level. Every JSON object is checked for duplicate keys, including nested objects. Invalid UTF-8, malformed JSON, duplicate keys, non-finite numbers (including overflowed numeric literals), lone Unicode surrogates in strings or keys, wrong types, unsupported versions, and nesting deeper than 32 object/array levels are rejected before any command runs. Numeric schema fields reject booleans explicitly (in Python, `bool` is an integer subtype). No implicit coercion or normalization is performed. The contract is limited to 4 MiB and the mappings array to 100,000 entries.

### Requirement object

Exactly `id` and `description` are required. `id` is a full-token ASCII match for `[A-Z][A-Z0-9_-]{0,63}` and is unique across requirements. `description` is a non-empty string of at most 2,000 characters. Requirements are mandatory in v1; there is no agent-controlled or optional status field.

### Check object

These fields are required: `id`, `description`, `argv`, `cwd`, `timeout_seconds`, `expected_exit_code`, and `assertions`. The only optional field is `output_limit_bytes`.

| Field | Type and constraints |
|---|---|
| `id` | Unique full-token ASCII identifier matching `[A-Z][A-Z0-9_-]{0,63}`. |
| `description` | Non-empty string, maximum 2,000 characters. |
| `argv` | Array of 1–128 strings; argv[0] is non-empty, other entries may be empty; each string at most 4,096 characters; total UTF-8 encoded argv at most 65,536 bytes; NUL forbidden. No shell string is accepted. |
| `cwd` | Relative path described in §2, non-empty and at most 4,096 characters. |
| `timeout_seconds` | JSON integer or decimal number, not bool, finite and within 0.1–3,600 inclusive. |
| `expected_exit_code` | Exact integer, not bool, from 0 through 255. |
| `assertions` | Object with exactly `stdout` and `stderr` objects. Both may contain empty assertion arrays; exit-code-only checks are valid. |
| `output_limit_bytes` | Optional exact integer, not bool, 1–67,108,864; applies independently to each stream. |

Each stream assertion object has exactly four arrays: `contains`, `not_contains`, `regex`, and `not_regex`. They may all be empty. Literal entries are non-empty strings up to 4,096 characters. Regex entries are strings of 1–1,024 characters, compiled with Python `re` during validation; invalid patterns and compilation recursion/overflow errors reject the entire contract. Each assertion array has at most 100 entries. Duplicate assertions are rejected.

Literal `contains` means case-sensitive substring presence; `not_contains` means absence. Regex assertions use Python regular-expression syntax, case-sensitive, no implicit flags, and `search` semantics (not full-string matching). Newlines remain in the captured stream; Python's default dot behavior applies. A regex may match the empty string, including on empty output. ET-002 evaluates regexes in a bounded worker, with a five-second timeout per assertion batch. ET-001 only validates and compiles patterns.

Reject directly detectable contradictions within one stream: identical required/forbidden patterns of the same kind, and a required literal containing any forbidden literal. Do not attempt general regex satisfiability or cross-kind contradiction detection.

### Mapping object and integrity

Each mapping has exactly `requirement_id` and `check_id`, both strings. Requirement IDs and check IDs are unique within their respective namespaces. The pair must refer to existing IDs and may occur only once. Every requirement must map to at least one check; every check must map to at least one requirement. A check mapped to multiple requirements executes once per run and its single result contributes to each mapped requirement. All requirements and checks are mandatory. There are no dependency edges in v1.

### Whole-document bounds and errors

Arrays and string limits above are checked before execution. Error messages identify the field, array index, or whole-document failure category without traceback or command launch. Validate the entire document and all references before a usable contract is returned. Empty requirement/check/mapping arrays, duplicate IDs or mappings, dangling references, orphan checks, uncovered requirements, unknown fields, wrong types, invalid cwd, and invalid regex all reject the contract.

### ET-001 public interfaces and error categories

- `engtools.models` exposes frozen `Requirement`, `StreamAssertions`,
  `OutputAssertions`, `Check`, `Mapping`, and `Contract` dataclasses. Sequences
  are tuples; the `Contract` retains `raw_bytes`, `sha256`, `source_path`, and
  the optional `expected_sha256`.
- `engtools.contract.load_contract(path, expected_sha256=None)` reads one
  bounded snapshot and returns a validated `Contract`.
  `parse_contract(raw, expected_sha256=None)` validates supplied raw bytes
  without filesystem access. `recheck_contract(contract)` compares the source
  path to the exact original bytes/digest. `ContractError` exposes a stable
  `category`; `ContractReadError` and `ContractChangedError` are controlled
  subclasses.
- Contract error categories are `malformed_json`, `invalid_utf8`,
  `duplicate_key`, `invalid_unicode`, `invalid_number`, `excessive_nesting`,
  `unsupported_version`, `wrong_type`, `unknown_field`, `missing_field`,
  `invalid_identifier`, `array_bounds`, `string_bounds`, `empty_string`,
  `invalid_argv`, `argv_bounds`, `invalid_cwd`, `numeric_bounds`,
  `duplicate_id`, `duplicate_assertion`, `invalid_regex`,
  `contradictory_assertions`, `dangling_reference`, `duplicate_mapping`,
  `orphan_check`, `uncovered_requirement`, `invalid_digest`,
  `digest_mismatch`, `contract_too_large`, `contract_io`,
  `contract_recheck_unavailable`, `contract_changed`, and `invalid_contract`.
- `engtools.paths` exposes `validate_root`, `validate_relative_cwd`,
  `resolve_cwd`, and `validate_evidence_root`; invalid paths raise
  `PathValidationError`.
- `engtools.runner.run_check(check, root)` returns frozen `ExecutionResult`
  with raw stream bytes, exact command/cwd/environment names, timestamps,
  duration, return code or signal, error reason, and timeout/overflow/
  interruption/decode flags. `exit_code_matches(expected)` is true only for
  normal, error-free exact completion. Stable runner error reasons include
  `cwd_validation`, `launch_failed`, `pipe_setup_failed`, `pipe_read_failed`,
  `runner_failed`,
  `parent_exited_with_descendants`, `parent_exited_with_open_pipes`,
  `output_limit_exceeded`, `timeout`, `interrupted`, `signal_terminated`,
  `invalid_utf8`, `cleanup_failed`, `reap_failed`, and
  `process_group_cleanup_incomplete`. Nonblocking would-block and EOF are
  normal stream states.

## 4. Runner behavior

1. Read and validate all contract bytes, optionally compare the raw-byte SHA-256 with an independently supplied expected digest, and resolve root/cwds before execution.
2. Execute one check at a time. Launch argv directly with `shell=False`, `stdin=DEVNULL`, and the declared cwd. Use a new Linux process session/group per check.
3. Use a minimal inherited environment allowlist (`PATH`, `HOME`, `LANG`, `LC_ALL`, `TMPDIR` when present); do not copy other parent variables. If `PATH` is absent, use deterministic `os.defpath`. Relative PATH entries are resolved using the child's cwd. Record environment variable names, not secret values.
4. Capture stdout and stderr separately as raw bytes. Default bound is 4 MiB per stream; optional `output_limit_bytes` (1–67,108,864) overrides the per-stream bound independently. When a limit is exceeded, mark the check ERROR, terminate the process group, and retain no more than the bounded captured bytes. ET-002 additionally enforces an aggregate 256 MiB raw-output budget while capturing across the run; exceeding it is ERROR, never PASS.
5. Decode captured streams as strict UTF-8 for later assertions. Invalid UTF-8 is a check ERROR; raw bytes remain available. Record exact argv, resolved cwd, environment variable names (not values), UTC start/end timestamps, monotonic duration, normal exit code or signal, raw stream bytes, error reason, and overflow/timeout/interruption flags.
6. Compare normal process exit status to the exact expected integer. Timeout, launch error, signal termination, interruption, output overflow, decoding failure, unexpected pipe read error, or cleanup failure is never an expected-exit pass. The monotonic execution deadline starts when launch returns and remains in force through normal-exit output draining; observing a normal exit does not waive an expired deadline. On timeout, overflow, interruption, setup/read failure, or a normally exited parent with surviving group members/held pipes, send SIGTERM to the process group, allow a fixed 0.5-second grace, then SIGKILL and reap; drain/close pipes within a bounded cleanup period. A child that deliberately escapes the process group can survive; this is not a sandbox and the limitation is recorded. `KeyboardInterrupt` is cleaned up and returned as an explicit interrupted result, never success.
7. ET-001 does not orchestrate a full run or publish evidence. ET-002 will record unstarted checks as NOT_RUN after interruption and the run as ERROR.

Commands can print credentials or other secrets. The runner must not echo raw captured output or environment values to diagnostics; future evidence containing output is sensitive. No automatic redaction can reliably identify secrets. The allowlist reduces but does not eliminate exposure. v0.1 does not perform executable sandboxing, network isolation, general resource controls, or secure secret redaction.

Executable lookup follows normal OS behavior: an argv[0] without a slash is resolved using the allowlisted `PATH`, or `os.defpath` if PATH is absent; relative PATH entries are interpreted from `cwd`. An argv[0] containing a slash is interpreted relative to `cwd` if not absolute. The path may change between lookup and execution.

## 5. Results and evidence

### Check and requirement outcomes

Check outcomes are `PASS`, `FAIL`, `ERROR`, and `NOT_RUN`. `FAIL` means the process completed normally but an exact exit or output assertion failed. `ERROR` means launch, timeout, signal, output limit/decoding, interruption, cleanup, or evidence/engine failure prevented a trustworthy assertion result. `NOT_RUN` means a mandatory check was not started, including after interruption. v0.1 has no check-level waiver.

Requirement outcome is derived from all mapped check outcomes: `ERROR` if any mapped check is ERROR; else `FAIL` if any is FAIL; else `NOT_RUN` if any is NOT_RUN; else `PASS` only if all mapped checks pass. No requirement can be verified by a manually entered status.

Overall outcome is `ERROR` if execution/evidence was interrupted or any mandatory check is ERROR; otherwise `FAIL` if any check failed; otherwise `BLOCKED` if an explicit prerequisite blocks execution; otherwise `PASS` only when every mandatory check passed. A residual NOT_RUN with no recorded cause is an engine ERROR, never PASS. `BLOCKED` and CLI code 4 are reserved for future work; v1 historical evidence rejects both and v0.1 must not invent blocked results. Exit codes distinguish CLI status from child exit status:

| CLI code | Meaning |
|---:|---|
| 0 | Requested operation succeeded; for `verify`, every mandatory check passed. For `validate`, contract valid. For `report`, valid report generated and the code reflects the historical run outcome as described below. |
| 1 | At least one check failed without a higher-precedence engine error. |
| 2 | Invalid invocation or invalid contract. |
| 3 | Engine, launch, interruption, evidence, or report-integrity error. |
| 4 | Reserved for blocked prerequisites; not emitted by current v0.1 behavior. |

If a run contains both errors and failures, return 3; if it contains failures and blocked prerequisites, return 1. A v0.1 verify run returns 0 only when all checks pass.

### Evidence layout and publication

Each run gets an unpredictable UUID-based safe `run_id` and a new directory under the owner-selected evidence root. Evidence includes:

- `contract.json`: exact validated contract snapshot.
- `run.json`: evidence schema/version, run ID, assignment identity, raw contract SHA-256, optional expected-digest comparison, supplied/resolved root, timestamps, overall outcome, requirement/check outcomes, exact command metadata, assertions, and links to stream artifacts.
- One stdout and stderr byte artifact per started check, including empty streams.
- `manifest.json`: relative artifact names, byte lengths and SHA-256 digests.

Evidence format has an independent `evidence_version` (`1`). Reports validate version, field types, safe relative artifact paths, run-ID/directory agreement, manifest hashes and sizes, contract hash, check/result references, and derived aggregate consistency before displaying data. Writers should create a private staging directory (0700 where supported), write files with restrictive permissions (0600 where supported), flush and close them, then atomically rename the staging directory to its final run ID on the same filesystem. A crash leaves a visibly incomplete staging directory, never a successful final run. Do not overwrite an existing run. Failure to publish yields code 3; best-effort diagnostic artifacts may remain in a staging directory and are not reportable runs.

The verifier stores no checksum of the report inside the report itself. A SHA-256 digest is useful for accidental corruption detection, not authentication when the writer and attacker share an account. A separately owner-supplied expected contract digest can be checked against raw bytes before execution and rechecked immediately before final publication. If the contract changes during a run, the run is ERROR and not green. This does not freeze target source files.

The run records check start/end times and exact command outcomes. Comprehensive source tree snapshots/fingerprints, detection of concurrent changes to all project files, and invalidation of results after later source changes are deferred. Results are historical evidence of checks at execution time, not evidence that the source tree is unchanged or accepted.

### Historical evidence

`report` reads only a complete final run directory; it never launches checks or validates the current target source tree. Missing, unsupported, malformed, tampered, or internally inconsistent evidence returns code 3 and a concise diagnostic. A valid historical PASS report prints `HISTORICAL RUN: PASS — declared checks passed at <time>; this report did not re-run verification` and returns 0; a valid historical FAIL report prints an unmistakable `HISTORICAL RUN: FAIL — checks failed; this report did not re-run verification` status and returns 1. Historical ERROR returns 3. BLOCKED/code 4 is rejected in v1 historical evidence. A report must recompute assertions and aggregate outcomes from recorded evidence; stored outcome labels are not authoritative. An unexplained NOT_RUN is ERROR and can never produce PASS.

## 6. CLI contract

`engtools` uses argparse-style syntax, writes normal results to stdout and concise diagnostics to stderr, and never prints a traceback for expected user/contract/child failures. Unexpected internal errors are reported as engine errors (3) with a diagnostic identifier; debug tracebacks are not emitted by default. Child stdout/stderr are stored in evidence, not interleaved into the CLI output.

### `validate`

```text
engtools validate --contract PATH --root PATH [--expected-contract-sha256 64_HEX]
```

Reads and completely validates the contract, root and cwd paths, and optional independently supplied digest. It does not execute commands or create a run. Success prints `CONTRACT VALID: <assignment_id> (<requirements> requirements, <checks> checks)` and returns 0. Invalid invocation/contract returns 2; filesystem or unexpected engine errors return 3.

### `verify`

```text
engtools verify --contract PATH --root PATH --evidence-dir PATH \
  [--expected-contract-sha256 64_HEX]
```

Validates everything before running any check, then executes all mandatory checks once and publishes evidence. It prints the final run ID, overall outcome, and evidence path; it does not print captured child output. Return 0, 1, 3, or reserved 4 according to the overall outcome. Invalid invocation/contract returns 2 before command launch. Evidence location must be owner-selected, writable, and outside the resolved target root.

### `report`

```text
engtools report --run RUN_ID --evidence-dir PATH
```

Validates and renders a complete historical run without launching commands. Prints assignment/run identity, explicit `HISTORICAL RUN` outcome, requirement and check outcomes, assertion failures and evidence references. Exit code reflects the historical outcome (0 PASS, 1 FAIL, 3 ERROR/corrupt evidence, 4 BLOCKED). A failed-run report therefore returns 1 even though rendering succeeded; its explicit historical marker explains that code. It never claims to establish current source state or owner acceptance.

No command accepts shell command text. `validate` and `report` never execute contract commands.

## 7. Runtime, packaging and deferred lifecycle

Target Linux first, Python >=3.10, standard-library-only runtime, and `unittest` tests. Use setuptools as build backend. Import source through `PYTHONPATH=src`. ET-001 has no CLI entry point; ET-002 adds it. Document Python 3.10 compatibility as unverified unless it is tested on Python 3.10. The build backend is packaging-time infrastructure, not a runtime dependency.

ET-001 implements typed preferably immutable models, strict contract parsing,
path validation, and bounded subprocess execution with permanent unit and
subprocess integration tests. Contract validation compiles every regex but
launches no command. Runner revalidates cwd immediately before launch and
returns raw execution observations without evaluating output assertions.
Assertions, run orchestration, aggregate outcomes, persistent evidence, and
reporting belong to ET-002.

No persistent progress database or incremental cache exists in v0.1. Every verify invocation executes every mandatory check afresh. Baselines, protected hashes, dirty-tree snapshots, lifecycle gates and owner waivers belong to later assignments.
