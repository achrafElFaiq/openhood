#!/bin/bash
# everything again: ./run_all.sh   (about 4 minutes; at most 3 scripts side by side)
cd "$(dirname "$0")" || exit 1
PY=../venv/bin/python
[ -d apps/gptr ] || bash prepare.sh
mkdir -p logs; go() { $PY -B "$1.py" > "logs/$1.txt" 2>&1; tail -1 "logs/$1.txt"; }
go test_compliance & go test_gptr & (go test_misc; go test_small) & wait
go test_compliance2 & go test_gptr_root & (go test_stray_bytes; go test_leave) & wait
$PY -B - <<'P'
import glob, json
out = []
for f in ("compliance", "compliance2", "gptr", "gptr_root", "small", "stray_bytes", "misc", "leave"):
    for r in json.load(open(f"results_{f}.json")): out.append({**r, "check": f"[{f}] {r['check']}"})
json.dump(out, open("results.json", "w"), indent=1, ensure_ascii=False)
print(len(out), {s: sum(r["status"] == s for r in out) for s in ("pass", "fail", "unspecified")})
for r in out:
    if r["status"] == "fail": print("FAIL", r["check"])
P
