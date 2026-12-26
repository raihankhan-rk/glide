#!/bin/bash
# reveal.sh <name>: click collapsed pill, screenshot shots/<name>.png, downscale to out/v.png
cd "${BENCH:-$(cd "$(dirname "$0")" && pwd)}"
${BENCH_PY:-python3} - <<'P'
import Quartz,time,os
for t in (Quartz.kCGEventLeftMouseDown,Quartz.kCGEventLeftMouseUp):
    Quartz.CGEventPost(Quartz.kCGHIDEventTap,Quartz.CGEventCreateMouseEvent(None,t,(float(os.environ.get("PILL_X",782)),float(os.environ.get("PILL_Y",56))),0)); time.sleep(0.1)
P
sleep 1.5; screencapture -x shots/$1.png; sips -Z 1024 shots/$1.png --out out/v.png >/dev/null
