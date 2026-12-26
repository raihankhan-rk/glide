#!/bin/bash
# b9.sh n : play the spoken request into the loopback; time from clip start to Calculator frontmost
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; cur=$(cat $B/out/current)
osascript -e 'tell application "Calculator" to quit'; sleep 2; open -a Safari; sleep 2
n0=$(grep -c . $B/out/app-$cur.log)
python3 - "$cur" "$1" <<'PY' | tee -a $B/out/b9.txt
import subprocess, sys, time, os
B=os.environ["BENCH"] + ""
t0=time.time(); p=subprocess.Popen(["afplay", f"{B}/fixtures/v-calc.wav"]); tf=None
while time.time()-t0<40:
    r=subprocess.run("lsappinfo info -only name $(lsappinfo front)",shell=True,capture_output=True,text=True).stdout
    if "Calculator" in r: tf=time.time(); break
    time.sleep(0.03)
p.wait(); print(sys.argv[1], sys.argv[2], "t0=%.3f"%t0, "front=", round(tf-t0,3) if tf else None)
PY
sleep 14; tail -n +$((n0+1)) $B/out/app-$cur.log > $B/out/b9-$cur-$1.log; grep " total " $B/out/b9-$cur-$1.log | tail -1
screencapture -x $B/shots/b9-$cur-$1.png
