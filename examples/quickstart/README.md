# Runnable quickstart

This example has no package dependencies beyond Python 3 and the standard
library. Keep the owner-editable `assignment.json` beside `demo_check.py`.
`DEMO_CHECK` maps to both requirements and executes only once per verification.

From the repository root, create an evidence directory **outside** the example
target, then validate, verify, and report:

```sh
EVIDENCE_DIR="$(mktemp -d)"
PYTHONPATH=src python3 -m engtools validate \
  --contract examples/quickstart/assignment.json \
  --root examples/quickstart

VERIFY_OUTPUT="$(PYTHONPATH=src python3 -m engtools verify \
  --contract examples/quickstart/assignment.json \
  --root examples/quickstart \
  --evidence-dir "$EVIDENCE_DIR")"
VERIFY_STATUS=$?
printf '%s\n' "$VERIFY_OUTPUT"
RUN_ID="$(printf '%s\n' "$VERIFY_OUTPUT" | sed -n 's/^RUN ID: //p')"
PYTHONPATH=src python3 -m engtools report \
  --run "$RUN_ID" \
  --evidence-dir "$EVIDENCE_DIR"
```

The verification succeeds with exit code 0 and prints its run ID. To demonstrate
a real assertion/exit mismatch, change the final argument in `assignment.json`
from `"pass"` to `"fail"`, rerun `verify`, and confirm that it publishes a
historical FAIL run and exits 1. `report` for that run also exits 1. Restore
`"pass"` before continuing. Preserve the output separately if the shell's
`set -e` behavior would otherwise stop on the intentionally expected exit 1.

Evidence contains captured command output and may contain sensitive data. It is
private to the creating account where supported, but same-account users can
read or alter it. Hashes detect accidental corruption, not malicious tampering.
Reports validate historical evidence only; they do not re-run checks, validate
current source files, authenticate evidence, or represent owner acceptance.
