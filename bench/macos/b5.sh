#!/bin/bash
# b5.sh n allow|deny : click Send approval trial. Buttons: accept (916,203), reject (681,203) in points
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current); PY=${BENCH_PY:-python3}
: > $B/out/events.log
$B/r.sh b5 $1-$2 "click Send" 60 5 http://127.0.0.1:${BENCH_PORT:-8790}/send.html | head -1
if [ "$2" = allow ]; then t=$($PY $B/clk.py ${AX:-916} ${AY:-203}); else t=$($PY $B/clk.py ${DX:-681} ${AY:-203}); fi
sleep 5; c=$(head -1 $B/out/events.log | cut -d' ' -f1)
echo "$cur $1 $2 clicks=$(grep -c send $B/out/events.log) allow_to_click=$([ -n "$c" ] && echo "$c - $t" | bc)" | tee -a $B/out/b5.txt
screencapture -x $B/shots/b5-$cur-$1-$2-after.png
