#!/bin/bash
# runs everything, 3 at a time, and writes results.json
cd "$(dirname "$0")"; mkdir -p out shots; rm -f out/*.json
one(){ if [ $1 = t0_startup ]; then ../venv/bin/python t0_startup.py; else bash run.sh $1; fi > out/$1.txt 2>&1; }
export -f one
printf '%s\n' t0_startup t1_overview t2_api t3_map t4_runs t5_big t6_look t7_empty t8_compare t9_small | xargs -P 3 -I{} bash -c 'one {}'
../venv/bin/python merge.py
