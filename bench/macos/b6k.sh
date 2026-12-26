#!/bin/bash
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
: > $B/out/events.log; n0=$(grep -c . $B/out/app-$cur.log)
$B/r.sh b6k $1 "click Next until you reach level 9" ${2:-600} 30 http://127.0.0.1:${BENCH_PORT:-8790}/stuck.html | head -1
tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/b6k-$cur-$1.log
echo "$cur $1 next_clicks=$(grep -c next $B/out/events.log) inputs=$(grep -c ' input ' $B/out/b6k-$cur-$1.log) looks=$(grep -c 'stream_to_line' $B/out/b6k-$cur-$1.log) $(grep ' total ' $B/out/b6k-$cur-$1.log | tail -1 | cut -d' ' -f3-)" | tee -a $B/out/b6k.txt
ffmpeg -loglevel error -y -i $B/shots/b6k-$cur-$1.png -vf "crop=1600:330:0:0" $B/out/v.png
