#!/bin/sh
# runs every test (3 at most side by side) and writes results.json
cd "$(dirname "$0")" || exit 1
mkdir -p work; rm -f work/*.json results.json
PY="${OH_PY:-../venv/bin/python}"
"$PY" t1_same.py > t1_same.out 2>&1 & "$PY" t2_runs.py > t2_runs.out 2>&1 & "$PY" t3_many.py uvloop > t3_many_uvloop.out 2>&1 & wait
"$PY" t3_many.py asyncio > t3_many_asyncio.out 2>&1 & "$PY" t4_small.py > t4_small.out 2>&1 & wait
"$PY" - <<'P'
import json, collections
rows = [r for n in ("same", "runs", "many-uvloop", "many-asyncio", "small") for r in json.load(open(f"work/{n}.json"))]  # a script that crashed has no file: stop here
json.dump(rows, open("results.json", "w"), indent=1, ensure_ascii=False)
print(len(rows), dict(collections.Counter(r["status"] for r in rows)))
for r in rows:
    if r["status"] != "pass": print(f"[{r['status']}] {r['check']}: expected {str(r['expected'])[:90]} / actual {str(r['actual'])[:90]}")
P
