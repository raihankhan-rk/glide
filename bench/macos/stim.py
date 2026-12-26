import sys
import time
import Quartz

src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
t = time.time()
if sys.argv[1] == "esc":
    for i in range(2):
        for d in (True, False):
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, Quartz.CGEventCreateKeyboardEvent(src, 53, d))
            time.sleep(0.03)
        time.sleep(0.15)
else:
    p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    for i in range(30):
        Quartz.CGEventPost(
            Quartz.kCGHIDEventTap,
            Quartz.CGEventCreateMouseEvent(
                src, Quartz.kCGEventMouseMoved, (p.x + 8 * i, p.y + 5 * i), 0
            ),
        )
        time.sleep(0.01)
print(f"{t:.3f}")
