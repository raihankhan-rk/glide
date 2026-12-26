#!/bin/bash
# shotcut.sh cold|front <n> : reset Shotcut, run one edit trial, then re-expand the pill and screenshot the reply
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
osascript -e 'tell application "System Events" to key code 53'; sleep 1; pkill -u "$USER" -if Shotcut.app; sleep 3; pkill -9 -u "$USER" -if Shotcut.app; while pgrep -u "$USER" -if Shotcut.app >/dev/null; do sleep 0.5; done; sleep 2
rm -f ~/Library/Application\ Support/Meltytech/Shotcut/autosave/*
find ~/Movies -maxdepth 2 -name "*.mlt" -newer $B/mkclips.sh -print   # projects left by earlier trials: delete by hand
if [ "$1" = cold ]; then osascript -e 'tell application "Safari" to activate'; sleep 2; $B/b8.sh $2; s=b8; else $B/b8v.sh $2; s=b8v; fi
grep " approve " $B/out/$s-$cur-$2.log; $B/reveal.sh $s-$cur-$2-reply
