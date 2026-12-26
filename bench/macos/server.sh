#!/bin/bash
# server.sh : fixture server on 127.0.0.1:${BENCH_PORT:-8790}; page events go to out/events.log
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; mkdir -p $B/out; pkill -f fixtures/server.py; nohup python3 $B/fixtures/server.py >/dev/null 2>&1 &
