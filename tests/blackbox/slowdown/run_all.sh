#!/bin/sh
# Timings: one script at a time. About 9 minutes.
cd "$(dirname "$0")" || exit 1
P=${PERF_PY:-../venv/bin/python}
for t in t1_sequential t2_code t3_concurrent t4_startup t5_growth t6_growth_big t7_lost_runs t8_limit t9_peak t10_backlog t11_dashboard_ext t12_child results; do echo "== $t"; "$P" $t.py || echo "$t stopped"; done
