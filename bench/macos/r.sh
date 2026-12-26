#!/bin/bash
# r.sh label n "prompt" [wait] [quiet] [prep-url]: Safari to front (optionally on a URL), run prompt, screenshot
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
osascript -e 'tell application "Calculator" to quit' 2>/dev/null
if [ -z "$NOPREP" ]; then U=${6:-http://127.0.0.1:${BENCH_PORT:-8790}/blank.html}
osascript -e "tell application \"Safari\"
activate
close (every tab of front window whose index is not 1)
set URL of front document to \"$U\"
end tell"; sleep 2.5; fi
$B/t.sh $1 "$3" --wait ${4:-120} --quiet ${5:-10} | python3 -c "
import sys,json; d=json.loads(sys.stdin.read()); d.pop('prompt'); d.pop('t0'); d['clicks']=len(d['clicks']); print(d)"
screencapture -x $B/shots/$1-$cur-$2.png
grep -E " (total|approve|next|input) " $B/out/app-$cur.log | tail -1
