#!/bin/bash
# ./run.sh databases ai_libraries ...   Each set runs on a copy outside the repository: openhood takes the repository an app is in as its project.
H="$(cd "$(dirname "$0")" && pwd)"; W="${OPENHOOD_TESTS:-${TMPDIR:-/tmp}/openhood-tests}"; mkdir -p "$W" "$H/results"
: "${OPENHOOD_VENV:?a Python 3.12 environment with openhood and the libraries of the set}"
ln -sfn "$OPENHOOD_VENV" "$W/venv"
for s in "$@"; do
  mkdir -p "$W/$s"; cp -R "$H/$s/." "$W/$s/"; echo "== $s"
  bash "$W/$s/run_all.sh"; cp "$W/$s/results.json" "$H/results/$s.json"
done
