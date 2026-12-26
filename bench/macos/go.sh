#!/bin/bash
# go.sh label [app] [timeout]: presses Return (prompt already typed in bar), logs t0 and time until <app> frontmost
B=${BENCH:-$(cd "$(dirname "$0")" && pwd)}; export BENCH=$B; L=$1; APP=$2; T=${3:-60}
python3 - "$L" "$APP" "$T" <<'PY'
import subprocess, sys, time, os
L, app, T = sys.argv[1], sys.argv[2], float(sys.argv[3])
out = open(os.environ["BENCH"] + "/out/runs.log", "a")
build = open(os.environ["BENCH"] + "/out/current").read().strip()
t0 = time.time()
subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 36'])
t1 = time.time()
front = None
if app:
    while time.time() - t1 < T:
        r = subprocess.run(["lsappinfo", "front"], capture_output=True, text=True).stdout.strip()
        n = subprocess.run(["lsappinfo", "info", "-only", "name", r], capture_output=True, text=True).stdout
        if app in n:
            front = time.time(); break
        time.sleep(0.03)
line = f"{build} {L} t_press={t1:.3f} keylat={t1-t0:.3f} front={(front - t1) if front else None}"
print(line); out.write(line + "\n")
PY
