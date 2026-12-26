#!/bin/bash
# launch.sh <label> : starts $GLIDE_APP (path to Glide.app) with timings; stderr is timestamped into out/app-<label>.log
# Needs GEMINI_API_KEY in the environment (inherited by the app, never written to disk).
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; L=${1:?label}; A=${GLIDE_APP:?set GLIDE_APP to the Glide.app to test}
: "${GEMINI_API_KEY:?set GEMINI_API_KEY}"
mkdir -p $B/out $B/shots; pkill -f "Glide.app/Contents/MacOS/Glide"; sleep 2
(GLIDE_TIMINGS=1 GLIDE_SHOW_IN_CAPTURE=1 nohup sh -c "'$A/Contents/MacOS/Glide' 2>&1 | python3 -u $B/ts.py >> $B/out/app-$L.log" >/dev/null 2>&1 &)
sleep 8; pgrep -f "Glide.app/Contents/MacOS/Glide" | head -1; echo "$L" > $B/out/current
