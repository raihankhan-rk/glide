#!/bin/bash
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current); n0=$(grep -c . $B/out/app-$cur.log)
open -a Shotcut; sleep 6
$B/t.sh b8v "open Shotcut, create a new project, import the three clips from ~/Movies/glide-test, put them on the timeline in order, and trim the second clip to about 2 seconds" --wait 900 --quiet 75 | cut -c1-80
tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/b8v-$cur-$1.log; screencapture -x $B/shots/b8v-$cur-$1-final.png
echo "$cur $1 inputs=$(grep -c ' input ' $B/out/b8v-$cur-$1.log) looks=$(grep -c stream_to_line $B/out/b8v-$cur-$1.log) approvals=$(grep -c ' approve ' $B/out/b8v-$cur-$1.log) $(grep ' total ' $B/out/b8v-$cur-$1.log | tail -1 | cut -d' ' -f3-)" | tee -a $B/out/b8v.txt
