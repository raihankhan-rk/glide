import sys
import time
import Quartz

x, y = float(sys.argv[1]), float(sys.argv[2])
src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
Quartz.CGEventPost(
    Quartz.kCGHIDEventTap, Quartz.CGEventCreateMouseEvent(src, Quartz.kCGEventMouseMoved, (x, y), 0)
)
time.sleep(0.15)
t = time.time()
for e in (Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp):
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateMouseEvent(src, e, (x, y), 0))
    time.sleep(0.04)
print(f"{t:.3f}")
