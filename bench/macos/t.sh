#!/bin/bash
# t.sh label "prompt" [--front App] [--wait s] [--quiet s]: one typed trial (see trial.py)
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B
${BENCH_PY:-python3} $B/trial.py "$@"
