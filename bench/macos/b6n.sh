#!/bin/bash
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
: > $B/out/events.log; n0=$(grep -c . $B/out/app-$cur.log)
$B/r.sh b6n $1 "follow the instruction on this page step by step until the page says Done" ${2:-900} 30 http://127.0.0.1:${BENCH_PORT:-8790}/multi2.html | head -1
tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/b6n-$cur-$1.log
echo "$cur $1 wrong=$(grep -c wrong $B/out/events.log) clicks_max=$(grep multi $B/out/events.log | awk '{print $3}' | sort -n | tail -1) inputs=$(grep -c ' input ' $B/out/b6n-$cur-$1.log) looks=$(grep -c 'stream_to_line' $B/out/b6n-$cur-$1.log) $(grep ' total ' $B/out/b6n-$cur-$1.log | tail -1 | cut -d' ' -f3-)" | tee -a $B/out/b6n.txt
