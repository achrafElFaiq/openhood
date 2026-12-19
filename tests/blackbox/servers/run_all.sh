#!/bin/bash
# Runs every test (at most 3 side by side) and writes results.json. Each script also runs alone: ../venv/bin/python tN_name.py
cd "$(dirname "$0")" || exit 1
PY="${TEST_PY:-../venv/bin/python}"
rm -rf out; mkdir -p out
for batch in "t1_launch t3_reload t4_crash" "t2_workers t6_two_apps" "t5_first_seconds t7_streams"; do
  for t in $batch; do "$PY" $t.py > out/$t.txt 2>&1 & done
  wait
done
"$PY" - <<'P'
import glob, json
from collections import Counter
r = [x for f in sorted(glob.glob("out/*.json")) for x in json.load(open(f))]
json.dump(r, open("results.json", "w"), indent=1)
for x in r:
    if x["status"] != "pass": print(x["status"].upper(), x["check"], "\n   expected", x["expected"][:200], "\n   actual  ", x["actual"][:200])
print(len(r), dict(Counter(x["status"] for x in r)))
P
grep -l Traceback out/*.txt
true
