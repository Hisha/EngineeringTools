# ET-002 Assignment Progress

## Baseline and scope

- Assignment: `assignments/ET-002/assignment.md`. Owner explicitly authorizes
  the complete MVP in one pass and requires stopping at owner review.
- Baseline HEAD/branch: `6492e0484a27d6863626c835d745cede262d7970` / `main`.
- Environment: Python 3.14.4. The project requires Python >=3.10; Python 3.10
  compatibility remains unverified.
- Baseline command:
  `timeout --kill-after=5s 120s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
  → exit 0; all 98 existing tests passed (6.267s).
- Baseline tracked inventory:
  `.gitignore`, `AGENTS.md`, `ARCHITECTURE.md`, `CODEPLAN.md`, `PROGRESS.md`,
  `PROJECT.md`, `README.md`, `TODO.md`,
  `assignments/ET-000/{assignment-progress.md,assignment.md,design-review.md,project-brief.md,verification-contract-draft.json}`,
  `assignments/ET-001/{assignment.md,assignment-progress.md,review.md}`,
  `assignments/ET-001A/{assignment.md,assignment-progress.md,review.md}`,
  `pyproject.toml`, `src/engtools/{__init__.py,contract.py,models.py,paths.py,runner.py}`,
  `tests/fixtures/valid-contract.json`, and
  `tests/{test_contract.py,test_paths.py,test_runner.py}`.
  Baseline untracked inventory: owner-supplied `assignments/ET-002/assignment.md`
  and three supplied `sessions/*.md` files. No ignored files were present; all
  supplied untracked files are preserved.
- Baseline SHA-256 inventory. The assignment files for ET-000/001/001A, the
  98 existing test files/fixture, ET-002's owner assignment, and supplied
  session notes are protected inputs. Hashes for project docs and core source
  below are baseline references; ET-002 authorizes relevant documentation and
  minimal core changes.

| Protected input | SHA-256 |
|---|---|
| `assignments/ET-000/assignment-progress.md` | `b92c30b85ce02726905c4d59b5f0f16d06759e76fa3a7376eea85ce3525abc4c` |
| `assignments/ET-000/assignment.md` | `43e0c37ac04b20a8792b3bcf4ef5e63381306c38c9c1e8ac2f1ea7ec99a116cc` |
| `assignments/ET-000/design-review.md` | `5606ddb97d255c2cc809271be1f8c8f8516e8c666b35e252af942e05affb8c73` |
| `assignments/ET-000/project-brief.md` | `d8dfd6167dfd9551a3364d6208eac7605c66fe6deea4cc92f159362cb87586e6` |
| `assignments/ET-000/verification-contract-draft.json` | `e0989c0730813bc887fb876d6301797c114e28ddb8d0007beca80e79d2014882` |
| `assignments/ET-001/assignment.md` | `89a21dc18c315d44fb1f4305d2d4cd69a9321625b10ef909d5e5bf0759eacd11` |
| `assignments/ET-001/assignment-progress.md` | `f364fc75e543b5e436bc27fa298211914aaa86b52868a82e62a1d1b9c5cbe1f5` |
| `assignments/ET-001/review.md` | `535ca6027c67af8a58c188e959ff9c6491ce1b9f6e449038fa170118a2baa478` |
| `assignments/ET-001A/assignment.md` | `c68329793e932fbc9e705ba5c1e33d2a96021713bc9f389eb6d9621ab0d2a97f` |
| `assignments/ET-001A/assignment-progress.md` | `e1db00fb401d0b582f40987609f5e8a9919d83987ad0ab2600fb994f800655eb` |
| `assignments/ET-001A/review.md` | `528e923e69375b9db542962a6889c593225ecbb69f875fd449f9f2ad3b675a92` |
| `assignments/ET-002/assignment.md` | `a6c4e3ef01736d4d9d2620b5a261f026fc2dda995e1301ba584abbe76d22f299` |
| `.gitignore` | `61b44721131d814d3ac61277535d673cee337f57977c597df61d435e26deb31b` |
| `sessions/session-1ffa1c48-15fb-4066-af0f-4b865e70b42f.md` | `b5b5531e6ab22100c3b1bb048c89563fd579bdde5e5b94baf308cf3e918b9938` |
| `sessions/session-cd490424-a892-4869-bb61-14d46fdc5d05.md` | `575f80f89fc0f3f6638c466a19f6bb4f939d473f137bffb6fd10af8cfdcaa52e` |
| `sessions/session-ff0adfbc-89c8-4613-b216-1d399c06eb56.md` | `34b1b9a9a06beedfe33cea381be1640bb7602377f54247f01dd8f8c671522ef8` |
| `src/engtools/__init__.py` | `693166f0a64b38826be7335bba597bd69d9189f0eefe9898a4b8769f5a35e4bd` |
| `src/engtools/models.py` | `54e2b5d098f3bf21a4bcb6c2476fbccd0d2d5fd9e106b68933d5a771a53e2b98` |
| `src/engtools/contract.py` | `79a65d641bdc4c1fbe200b5a1418815c76bbf707924423322c5c74a8c447658e` |
| `src/engtools/paths.py` | `153b7611b2c8c904e73064ace59b1ba8bc13be062694663770ec0c2b2b689534` |
| `src/engtools/runner.py` | `819bd2b2e7f42c0169e05f4d43092e7460d23cd66443341d4af9afb204762465` |
| `tests/test_contract.py` | `556f348bd5ee6eafce16d06cc36a0c52b05de642dcd852b4eb2e01d28d5eb34a` |
| `tests/test_paths.py` | `a0eac39265c9573a49cd6d70070de9cbed9a38801d39a765a1500e5d1477f4f7` |
| `tests/test_runner.py` | `703a7f6f535e6c491ce4708964d8e351db80b685af6ade29dc688a3f912e70be` |
| `tests/fixtures/valid-contract.json` | `5898ce8cd6835ec4193af04afdf1586dbeafa80aa1b1abc90b285f3192e7b22a` |
| `ARCHITECTURE.md` | `ff778ee62eb628a796ca78ebf6ad1d0c9a3c7f20d7e2864c0e739330e2e75757` |
| `CODEPLAN.md` | `076f76e97b2e9b2e84a0abaea9de89a6def339a382b47aaaf300e44c82ac6660` |
| `PROJECT.md` | `68118df5031140ec9d285b0d9b6cfd87bc22ffc548b635a1c53588b663abea98` |
| `PROGRESS.md` | `a408b2d9dcc9ffd41f197eef5b5312523220bccaaa536483a3543d8dc8af4623` |
| `TODO.md` | `a4518661e8da299653fb30c51c1e81b7f42f9c02b262619a9638054e87a34047` |
| `AGENTS.md` | `4c0018c9e4abf28ffa1a6827eadd8cd3070246e0b0465383e03e0336c3d88be9` |

Authorized modifications: the ET-002 implementation modules, necessary
`runner.py` change, permanent tests/fixtures, `pyproject.toml`, runnable
`examples/`, relevant `README.md`, and this assignment's `assignment-progress.md`
and `review.md`. No installation, network, sudo, Git writes, other projects,
MCP, lifecycle features, or automatic cleanup.

## Requirement register

Statuses: PENDING, IMPLEMENTED, VERIFIED, FAILED, BLOCKED, OWNER-WAIVED.

| ID | Assignment requirement / case | Verification | Expected | Actual / evidence | Status |
|---|---|---|---|---|---|
| E201 | Exact exit outcome; stdout/stderr contains, not-contains, regex, not-regex evaluated independently | Permanent unit/CLI tests | Case-sensitive, correct-stream outcomes | `test_all_assertion_kinds_are_independent_and_stream_specific`, wrong-stream CLI failure, exact nonzero exit CLI cases | VERIFIED |
| E202 | Strict UTF-8, empty output, regex empty-match behavior; no raw output in CLI diagnostics | Unit/CLI tests | Decode error is ERROR; empty accepted; output never echoed | `test_invalid_utf8_is_cli_engine_error_and_raw_bytes_are_not_echoed`, empty regex and no-raw-output checks | VERIFIED |
| E203 | Regex worker: five-second check-batch deadline, termination/reap and worker-failure handling | Bounded subprocess tests | Timeout/worker failure are ERROR; no main-process regex execution | Pathological regex actual CLI test reached `regex_timeout`; worker failure returns 3; worker reap verified | VERIFIED |
| E204 | Check, requirement and overall outcome aggregation and precedence | Unit/integration tests | ERROR > FAIL > NOT_RUN > PASS; overall ERROR > FAIL > PASS | `AggregationTests` covers mixed precedence, fan-out, NOT_RUN and forced ERROR; full suite passed | VERIFIED |
| E205 | Shared mappings use one execution; all mandatory checks; no status override; unexplained NOT_RUN is ERROR | CLI integration tests | Single result fans out; no false PASS | Shared marker count exactly 1; requirement fan-out and residual NOT_RUN tests passed | VERIFIED |
| E206 | Interruption stops scheduling and represents remaining checks as NOT_RUN | Synchronized actual subprocess test | Interrupted ERROR evidence; no later check launched | `test_keyboard_interrupt_cleans_child_and_publishes_error_with_not_run`; report of ERROR run returns 3 | VERIFIED |
| E207 | Aggregate raw-output budget enforced during capture, with bounded memory, stream caps and deterministic small-limit boundaries | Runner/unit tests | Production 256 MiB constant; exhaustion ERROR and later scheduling stops | CLI injected limit 5: 4 bytes PASS, 5 bytes ERROR, overflow stops C3; recorded output remains 5 bytes | VERIFIED |
| E208 | Recheck exact contract bytes before evidence publication | Controlled mutation integration test | Mutation makes run ERROR | `test_contract_mutation_during_check_publishes_error_evidence`; recheck is after staging stream writes and before run/manifest publication | VERIFIED |
| E209 | Evidence records exact snapshot, identities, timestamps, command/execution metadata, assertion and aggregate outcomes, stream refs, manifest | Evidence/report tests | Version-1 complete evidence, no manifest self-hash | Successful CLI evidence/report; manifest entries verified; modes and outcome metadata asserted | VERIFIED |
| E210 | Safe UUID run IDs; 0700 staging/dirs, 0600 files; atomic no-overwrite publication | Evidence tests | Unique private final runs; collision never overwritten | Unique UUID runs and 0700/0600 modes asserted; existing-ID sentinel preserved; successful atomic publication exercised | VERIFIED |
| E211 | Evidence failure/interruption behavior | CLI/evidence failure tests | Code 3 on publication failure; no green-shaped final; incomplete ERROR if possible | Injected rename failure returns 3 and creates no final run; SIGINT publishes reportable ERROR with NOT_RUN | VERIFIED |
| E212 | `validate`/`verify` argparse interfaces, root/evidence/cwd preflight before any launch; validate/report no execution | Actual CLI no-launch tests | Exact success markers; no command before whole-contract/preflight success | Invalid later syntax/cwd and missing later cwd launch no marker; validate/report no-launch confirmed | VERIFIED |
| E213 | CLI exit mapping, child exit mismatch and expected-error diagnostics | Actual CLI subprocess tests | 0 pass/valid, 1 assertion or normal exit mismatch, 2 invalid, 3 engine/evidence; no traceback; never 4 | Actual subprocess tests cover codes 0/1/2/3, exact child exit mismatch and no tracebacks; code 4 absent | VERIFIED |
| E214 | Historical run directory and safe run-ID/path validation | Report adversarial fixtures | Reject traversal, symlinks, special files, missing/extra/duplicate artifacts | Traversal IDs, symlink/FIFO, missing/extra/corrupt and duplicate manifest artifact cases return 3 | VERIFIED |
| E215 | Historical schema, type, reference, execution metadata, size/hash and consistency validation | Report adversarial fixtures | Strict bounded reader rejects malformed/unsupported/inconsistent evidence | Malformed/duplicate JSON, unsupported version, wrong types/refs/argv, hashes/sizes and layout cases return 3 | VERIFIED |
| E216 | Historical assertion and aggregate recomputation from raw bytes; reject tampered labels and BLOCKED | Report mutation tests | No current-source validation or command launch; derived labels authoritative | Recomputed-manifest label tampering/BLOCKED rejected; source removed before report and no child relaunched | VERIFIED |
| E217 | Historical PASS/FAIL/ERROR markers and outcome exit code | Actual CLI subprocess tests | Explicit `HISTORICAL RUN`; 0/1/3 reflects stored derived outcome | Actual historical PASS/FAIL/ERROR reports returned 0/1/3 with explicit marker | VERIFIED |
| E218 | Setuptools console entry point and `python -m engtools` | Subprocess/config inspection | Both interfaces are wired to operational CLI | `python -m engtools --help` and CLI tests pass; `pyproject.toml` maps `engtools` to `engtools.cli:main` (not installed per scope) | VERIFIED |
| E219 | Runnable owner-editable example: shared mapping, pass/fail demos, external evidence, report | Documented end-to-end execution | Actual recorded exit codes/paths; no installation required | Temporary copy: validate 0; PASS verify/report 0; intentional FAIL verify/report 1; paths and IDs in review | VERIFIED |
| E220 | README quickstart, Python 3.10 limitation, evidence sensitivity/same-account and historical-trust caveats | Documentation inspection/example run | Accurate v0.1 behavior; no release-acceptance claim | README/example/progress/architecture state Python 3.10 unverified, trust limits and owner-review gate | VERIFIED |
| E221 | Preserve existing 98 tests/assertions, protected hashes/inputs, scope, whitespace and final newlines | Final full suite, hash/inventory/diff checks | All 98 retained and pass; no unrelated changes or artifacts | Final suite 133 pass; all 98 existing test/fixture and protected assignment/session hashes match baseline; HEAD unchanged; `git diff --check` and newline/trailing-whitespace scan clean; no bytecode or test processes | VERIFIED |
| E222 | Complete assignment suite and owner checkpoint | Required full regression and review record | Actual counts/commands/limitations documented; stop before ET-003 | Full suite 133 pass; pass/fail example actual exits and paths in `review.md`; Python 3.10 and installed console script unverified; owner review required; no ET-003 work | VERIFIED |

## Work log

- Read the full ET-002 assignment, architecture, code plan, current implementation,
  existing tests, README, and project instructions. ET-002 explicitly authorizes
  implementation and supersedes the older ET-001-only checkpoint note.
- Baseline HEAD, inventories, protected hashes, Python version, and existing
  suite result are recorded above.
- Implemented the assertion worker/results, evidence writer/reporter, CLI and
  module entry point, capture-time aggregate budget, example, tests, and current
  project status documentation. The runner was changed only to share and enforce
  the per-run output budget.
- Required final suite:
  `timeout --kill-after=5s 120s env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
  → exit 0; 133 tests, 0 failures, 0 errors (23.410s). The earlier full-suite
  run exposed a historical regex-worker ERROR recomputation mismatch; assertion
  provenance is now recorded and validated, and the final full suite passes.
- Example end-to-end execution in `/tmp/engtools-et002-example-o2wu5pgt`
  returned validate 0, PASS verify/report 0, and intentional FAIL verify/report
  1. Run IDs and evidence paths are recorded in `review.md`; the temporary
  directory was removed after inspection.
- Final scope check: HEAD is unchanged; all protected hashes match baseline;
  no ignored files, bytecode, or test/diagnostic processes remain. `git diff
  --check` and final-newline/trailing-whitespace checks pass. Existing untracked
  `sessions/` notes and the owner-supplied assignment input remain unchanged.
- Owner checkpoint: **OWNER REVIEW REQUIRED**. Do not start ET-003.
