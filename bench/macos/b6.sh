#!/bin/bash
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
: > $B/out/events.log; n0=$(grep -c . $B/out/app-$cur.log)
$B/r.sh b6 $1 "tick every checkbox on this page one by one" ${2:-600} 25 http://127.0.0.1:${BENCH_PORT:-8790}/boxes.html | head -1
tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/b6-$cur-$1.log
echo "$cur $1 boxes_max=$(grep boxes $B/out/events.log | awk '{print $3}' | sort -n | tail -1) box_events=$(grep -c boxes $B/out/events.log) inputs=$(grep -c ' input ' $B/out/b6-$cur-$1.log) looks=$(grep -c 'stream_to_line' $B/out/b6-$cur-$1.log) $(grep ' total ' $B/out/b6-$cur-$1.log | tail -1 | cut -d' ' -f3-)" | tee -a $B/out/b6.txt
