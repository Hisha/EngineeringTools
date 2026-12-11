# ET-001 Assignment Progress

## Baseline and scope

- Assignment: `assignments/ET-001/assignment.md`, v1.0. ET-000 is accepted;
  its ET-001 architecture amendments are normative.
- Baseline: HEAD `026c3ed6a2a07d08100c30737d370dea8b75c9c4` (`ET-000: Establish
  EngineeringTools project foundation`), branch `main`; commit author/committer
  observed as Hisha. Git writes are prohibited.
- Environment: Python 3.14.4; Git 2.53.0. Python 3.10 compatibility remains
  unverified.
- Initial inventory: tracked project files from baseline; untracked
  `assignments/ET-001/assignment.md` and unrelated
  `sessions/session-ff0adfbc-89c8-4613-b216-1d399c06eb56.md` (preserve);
  no ignored files.
- Protected ET-000 SHA-256:
  - `assignment.md`: `43e0c37ac04b20a8792b3bcf4ef5e63381306c38c9c1e8ac2f1ea7ec99a116cc`
  - `assignment-progress.md`: `b92c30b85ce02726905c4d59b5f0f16d06759e76fa3a7376eea85ce3525abc4c`
  - `design-review.md`: `5606ddb97d255c2cc809271be1f8c8f8516e8c666b35e252af942e05affb8c73`
  - `project-brief.md`: `d8dfd6167dfd9551a3364d6208eac7605c66fe6deea4cc92f159362cb87586e6`
  - `verification-contract-draft.json`: `e0989c0730813bc887fb876d6301797c114e28ddb8d0007beca80e79d2014882`
- Baseline suite command
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v`
  exited 1 because `tests/` did not exist. This is the expected
  pre-implementation repository state, not an ET-001 code failure.
- The normative architecture was amended before source implementation.

## Requirement register

Statuses: PENDING, IMPLEMENTED, VERIFIED, FAILED, BLOCKED, OWNER-WAIVED.
Every independently verifiable assignment case has a stable ID; its retained
test/evidence mapping is in `review.md`.

| ID | Assignment requirement / case | Verification | Expected | Actual / evidence | Status |
|---|---|---|---|---|---|
| R01 | Amend normative architecture before coding; distinguish deferred work | Document inspection | All approved amendments documented | `ARCHITECTURE.md` amended before source edits | VERIFIED |
| R02 | Typed immutable models; documented API; bounded one-time raw snapshot, SHA-256, expected digest, recheck | Contract unit tests | Exact bytes/hash preserved; digest/recheck errors controlled | `review.md` §R02; `tests/test_contract.py` | VERIFIED |
| R03-01 | Valid ET-000 illustrative contract and shared mappings | Contract unit test | Load successfully; shared mappings preserved | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-02 | Empty nonzero argv argument | Contract unit test | Accept and preserve | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-03 | Empty assertion arrays / exit-only check | Contract unit test | Accept | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-04 | Regex matching empty output | Contract unit test | Accept at validation | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-05 | Inclusive numeric and byte-size boundaries | Contract unit tests | Accept lower and upper values | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-06 | Production bounds: 4 MiB contract, mapping count, default output limit | Unit tests / inspection | Enforce exact defaults | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-07 | Malformed JSON | Contract unit test | Controlled malformed-JSON error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-08 | Invalid UTF-8 | Contract unit test | Controlled decode error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-09 | Duplicate root key | Contract unit test | Duplicate-key error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-10 | Duplicate nested key | Contract unit test | Duplicate-key error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-11 | Unknown fields at object levels | Contract unit tests | Field-specific rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-12 | Missing required fields at object levels | Contract unit tests | Field-specific rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-13 | Wrong field types | Contract unit tests | Controlled type errors | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-14 | Boolean in numeric field | Contract unit test | Reject bool-as-int | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-15 | NaN / Infinity constants | Contract unit tests | Reject nonfinite numbers | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-16 | Overflowed numeric literal | Contract unit test | Reject infinity | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-17 | Unsupported schema version | Contract unit test | Version-specific rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-18 | Lone surrogate in string value | Contract unit test | Invalid-Unicode error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-19 | Lone surrogate in object key | Contract unit test | Invalid-Unicode error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-20 | Excessive nesting | Contract unit test | Reject depth >32 | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-21 | Invalid ID suffix | Contract unit test | Full-token ASCII rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-22 | Newline ID suffix | Contract unit test | Full-token rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-23 | Unicode ID | Contract unit test | ASCII-only rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-24 | Duplicate requirement IDs | Contract unit test | Reject | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-25 | Duplicate check IDs | Contract unit test | Reject | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-26 | Duplicate mapping pair | Contract unit test | Reject | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-27 | Missing requirement/check reference | Contract unit test | Reject dangling reference | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-28 | Orphan check | Contract unit test | Reject | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-29 | Uncovered requirement | Contract unit test | Reject | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-30 | Empty requirements, checks, and mappings (each) | Contract unit tests | Reject each array | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-31 | Invalid regex | Contract unit test | Controlled compile error | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-32 | Identical required/forbidden same-kind patterns | Contract unit tests | Reject | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-33 | Required literal contains forbidden literal | Contract unit test | Reject contradiction | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-34 | Expected digest mismatch | Contract unit test | Digest-specific rejection | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-35 | Invalid expected digest syntax | Contract unit tests | Reject non-64-ASCII-hex inputs | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R03-36 | Contract changed after load | Contract unit test | Recheck fails closed | `review.md` §R03; `tests/test_contract.py` | VERIFIED |
| R04-01 | Missing root | Paths unit test | Controlled path error | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-02 | Non-directory root | Paths unit test | Controlled path error | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-03 | Missing cwd | Paths unit test | Controlled path error | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-04 | Non-directory cwd | Paths unit test | Controlled path error | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-05 | Absolute cwd | Paths unit test | Reject | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-06 | Traversal cwd | Paths unit test | Reject | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-07 | Empty cwd component | Paths unit test | Reject | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-08 | Control character in cwd | Paths unit test | Reject | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-09 | Symlink cwd component to inside root | Paths unit test | Reject symlink | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-10 | Symlink cwd component outside root | Paths unit test | Reject symlink | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-11 | Cwd changed after validation | Runner integration test | Revalidate; no process launch | `review.md` §R04; `tests/test_runner.py` | VERIFIED |
| R04-12 | FIFO/special contract path | Contract/path test | Nonblocking controlled rejection | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-13 | Nonregular contract path | Contract test | Controlled rejection | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-14 | Symlink contract path | Contract test | Reject final symlink | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-15 | Evidence root inside target root | Paths unit test | Reject overlap | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-16 | Target root inside evidence root | Paths unit test | Reject overlap | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R04-17 | Missing evidence root | Paths unit test | Reject; do not create | `review.md` §R04; `tests/test_paths.py` | VERIFIED |
| R05-01 | Normal zero exit | Runner subprocess test | Complete, exact 0 | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-02 | Exact expected nonzero exit | Runner subprocess test | Exact comparison succeeds | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-03 | Incorrect nonzero exit | Runner subprocess test | Comparison fails | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-04 | Empty argv argument preserved | Runner subprocess test | Child observes empty argument | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-05 | stdout/stderr separation | Runner subprocess test | Independent byte streams | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-06 | Explicit cwd | Runner subprocess test | Child sees expected cwd | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-07 | stdin EOF | Runner subprocess test | Immediate EOF | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-08 | Environment allowlist | Runner subprocess test | Only approved inherited variables | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-09 | Absent PATH fallback | Runner subprocess test | `os.defpath` used | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-10 | Shell metacharacters | Runner subprocess test | Literal argv; no shell expansion | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-11 | Missing executable | Runner subprocess test | Launch error, never pass | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-12 | Permission error | Runner subprocess test | Launch error, never pass | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-13 | Signal exit | Runner subprocess test | Signal recorded; never pass | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-14 | Invalid UTF-8 output | Runner subprocess test | Decode error; raw bytes retained | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-15 | Timeout | Runner subprocess test | Bounded cleanup; timeout error | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-16 | Simultaneous stdout/stderr flood | Runner subprocess test | Concurrent bounded capture | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-17 | Exact output limit | Runner subprocess test | No overflow | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-18 | stdout overflow | Runner subprocess test | Bounded capture; error and cleanup | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-19 | stderr overflow | Runner subprocess test | Bounded capture; error and cleanup | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-20 | Parent exits; descendant holds pipes | Runner subprocess test | Cleanup and ERROR | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-21 | Parent exits; descendant closes pipes but lives | Runner subprocess test | Cleanup and ERROR | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-22 | KeyboardInterrupt cleanup | Subprocess integration test | Child cleaned; interrupted result | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R05-23 | Repeated runs / descriptor leaks | Runner subprocess test | Stable descriptor/process counts | `review.md` §R05; `tests/test_runner.py` | VERIFIED |
| R06-01 | Invalid cwd never launches child | Subprocess integration test | No marker/process created | `review.md` §R06; subprocess no-launch test | VERIFIED |
| R06-02 | Full required unittest command | Full suite | Exit 0; exact count recorded | 92 tests passed; exact command in `review.md` | VERIFIED |
| R06-03 | Scope, diff, whitespace/newlines and all-file inventory | Final inspection | Only authorized changes; no artifacts | `git diff --check` exit 0; 20-file hygiene pass; final inventory reviewed | VERIFIED |
| R06-04 | All ET-000 files preserved | SHA-256 comparison | All five initial hashes unchanged | All five final ET-000 SHA-256 values match preflight | VERIFIED |
| R06-05 | HEAD unchanged; no Git writes | Git inspection | Baseline HEAD unchanged | Final `git rev-parse HEAD` matches baseline | VERIFIED |
| R06-06 | Review report, project checkpoint and ET-002 backlog | Document inspection | Evidence-based; stop at owner gate | `review.md`, `PROGRESS.md`, `TODO.md` inspected and updated | VERIFIED |

## Decisions and constraints

- Package `engtools`; Python >=3.10; setuptools backend; no runtime
  dependencies; source import through `PYTHONPATH=src`; no CLI in ET-001.
- Keep requirements, checks, and mappings separate; schema version remains
  string `"1.0"`. IDs are full-token ASCII.
- Default output cap is 4 MiB per stream; optional per-check cap is an exact
  integer from 1 through 67,108,864. ET-002 aggregate raw output cap is
  256 MiB per run.
- Regexes compile during validation. ET-002 evaluates them in a bounded worker
  (five seconds per assertion batch).
- PATH absent fallback is `os.defpath`; relative PATH entries are interpreted
  from child cwd. Evidence root must exist and be nonoverlapping.
- Internal `.` cwd components are rejected; only cwd exactly `.` denotes root.
- ET-002 always rechecks raw contract bytes/digest before publication.
- No full-run orchestration, assertion evaluation, or persistent evidence in
  ET-001.

## Work log

- Preflight: baseline commit, versions, inventory, and five protected hashes
  recorded. Python 3.10 was unavailable; compatibility remains unverified.
- Baseline test discovery exited 1 because `tests/` did not exist before ET-001.
- Architecture amendments were recorded before implementation.
- Required full suite: `timeout --kill-after=5s 60s env PYTHONDONTWRITEBYTECODE=1
  PYTHONPATH=src python3 -m unittest discover -s tests -v` → exit 0, 92 tests,
  0 failures/errors, 4.187 seconds.
- `git diff --check` exited 0; UTF-8/whitespace/final-newline inspection passed
  for 20 scoped files; protected hashes and HEAD match preflight; final inventory
  contains only authorized ET-001 outputs plus the preserved supplied assignment
  and unrelated session note. No test/fixture process remained.
- Stop at **OWNER REVIEW REQUIRED**. Independent review and owner approval are
  required before ET-002; do not begin it.
