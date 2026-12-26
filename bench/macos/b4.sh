#!/bin/bash
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
for i in 1 2 3; do
  $B/r.sh b4a $i "open a new tab and search for blue whales" 90 8
  NOPREP=1 $B/r.sh b4b $i "scroll down" 60 6
  echo "tabs=$(osascript -e 'tell application "Safari" to get count of tabs of front window') url=$(osascript -e 'tell application "Safari" to get URL of front document' | cut -c1-70)"
done
echo "approve lines: $(grep -c ' approve ' $B/out/app-$cur.log)"
