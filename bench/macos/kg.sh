#!/bin/bash
# kg.sh <tag>: type "keep going", log slice + screenshot
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current); n0=$(grep -c . $B/out/app-$cur.log)
$B/t.sh kg "keep going" --wait 600 --quiet 10 | cut -c1-40
tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/$1.log; screencapture -x $B/shots/$1.png
echo "$1 inputs=$(grep -c ' input ' $B/out/$1.log) looks=$(grep -c stream_to_line $B/out/$1.log) approvals=$(grep -c ' approve ' $B/out/$1.log) $(grep ' total ' $B/out/$1.log | tail -1 | cut -d' ' -f3-)" | tee -a $B/out/b8.txt
sips -Z 1024 $B/shots/$1.png --out $B/out/v.png >/dev/null
