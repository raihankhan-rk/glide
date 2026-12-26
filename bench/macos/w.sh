#!/bin/bash
# w.sh label n [quiet] [max]: wait until app log quiet for $3 s (or $4 s), then slice log from line count in out/n0 and screenshot
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current); L=$B/out/app-$cur.log; q=${3:-60}; t0=$(date +%s)
while :; do now=$(date +%s); m=$(stat -f %m $L); [ $((now-m)) -ge $q ] && break; [ $((now-t0)) -ge ${4:-900} ] && break; sleep 2; done
tail -n +$(( $(cat $B/out/n0)+1 )) $L > $B/out/$1-$cur-$2.log; screencapture -x $B/shots/$1-$cur-$2-final.png
echo "$cur $2 waited=$(( $(date +%s)-t0 )) inputs=$(grep -c ' input ' $B/out/$1-$cur-$2.log) looks=$(grep -c stream_to_line $B/out/$1-$cur-$2.log) approvals=$(grep -c ' approve ' $B/out/$1-$cur-$2.log) totals=$(grep ' total ' $B/out/$1-$cur-$2.log | awk '{printf "%s ",$4}') front=$(lsappinfo info -only name $(lsappinfo front))"
