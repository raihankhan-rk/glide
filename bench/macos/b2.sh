#!/bin/bash
# b2.sh n : one trial of the Calculator compute task on the current build
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
osascript -e 'tell application "Calculator" to quit'; sleep 2; open -a Safari; sleep 2
$B/t.sh b2 "open Calculator and compute 1234 times 5678" --front Calculator --wait 150 --quiet 10
screencapture -x $B/shots/b2-$cur-$1.png
