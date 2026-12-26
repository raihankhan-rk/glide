#!/bin/bash
# b7.sh n esc|mouse : start the stepwise task, interrupt after 12 s, measure when actions stop
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current); PY=${BENCH_PY:-python3}
: > $B/out/events.log; n0=$(grep -c . $B/out/app-$cur.log)
osascript -e "tell application \"Safari\"
activate
close (every tab of front window whose index is not 1)
set URL of front document to \"http://127.0.0.1:${BENCH_PORT:-8790}/multi2.html\"
end tell"; sleep 2.5
$B/t.sh b7 "follow the instruction on this page step by step until the page says Done" --wait 12 >/dev/null
t=$($PY $B/stim.py $2); sleep 8
tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/b7-$cur-$1-$2.log
python3 - $t $B/out/events.log $B/out/b7-$cur-$1-$2.log "$cur $1 $2" <<'PY' | tee -a $B/out/b7.txt
import sys
t=float(sys.argv[1]); ev=[float(l.split()[0]) for l in open(sys.argv[2]) if "/multi" in l or "/wrong" in l]
lg=[l.split() for l in open(sys.argv[3]) if l.split()[1:2]==["glide"]]
inp=[float(l[0]) for l in lg if l[2]=="input"]; tot=[float(l[0]) for l in lg if l[2]=="total"]; last=float(lg[-1][0])
after=[e-t for e in ev if e>t]; ia=[i-t for i in inp if i>t]
print(sys.argv[4], f"clicks_before={len(ev)-len(after)} page_clicks_after={len(after)} last_page_click_after={max(after) if after else None} inputs_after={len(ia)} last_input_after={round(max(ia),3) if ia else None} task_end={round(tot[-1]-t,3) if tot and tot[-1]>t else None} last_log={round(last-t,3)}")
PY
screencapture -x $B/shots/b7-$cur-$1-$2.png
