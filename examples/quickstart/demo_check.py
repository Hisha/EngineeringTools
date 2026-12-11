"""Tiny local command used by the EngineeringTools quickstart contract."""

import sys

if len(sys.argv) != 2 or sys.argv[1] not in {"pass", "fail"}:
    print("usage: demo_check.py pass|fail", file=sys.stderr)
    raise SystemExit(2)

if sys.argv[1] == "fail":
    print("intentional demo failure")
    raise SystemExit(7)

print("demo-ok")
