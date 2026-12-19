#!/bin/bash
# Runs everything (about 2 minutes), 3 scripts at once, then writes results.json
cd "$(dirname "$0")"; export PY="${PY:-$PWD/../venv/bin/python}" PYTHONDONTWRITEBYTECODE=1; mkdir -p work
go() { echo "== $*"; "$PY" "$@" > "work/$(echo "$*" | tr ' ' '_').txt" 2>&1 || echo "   $* did not finish"; tail -1 "work/$(echo "$*" | tr ' ' '_').txt"; }
go t1_routes.py asyncio & go t1_routes.py uvloop & go t3_edges.py & wait
go t2_many.py asyncio & go t2_many.py uvloop & go t4_dashboard.py & wait
go t5_minimal.py
"$PY" - <<'P'
import glob, json
r = [x | {"script": f.split("/")[-1].split(".")[0]} for f in sorted(glob.glob("work/*.results.json")) for x in json.load(open(f))]
json.dump(r, open("results.json", "w"), indent=1)
print("total", {s: sum(x["status"] == s for x in r) for s in ("pass", "fail", "unspecified")})
P
