"""Run:  python test_python.py     (needs numpy + opencv for the detector tests)"""
import numpy as np
import cv2
from tracker import ZoneTracker
from detector import detect_card

fails = 0
def check(label, ok):
    global fails
    print(("  PASS  " if ok else "  FAIL  ") + label)
    fails += 0 if ok else 1

def card(bgr, size=(480, 320), box=(60, 100, 260, 380)):
    frame = np.full((size[0], size[1], 3), 90, np.uint8)       # gray classroom
    x1, y1, x2, y2 = box
    frame[y1:y2, x1:x2] = bgr
    return frame

print("== detector")
for letter, bgr in {"A": (30, 30, 210), "B": (200, 90, 40), "C": (60, 170, 70), "D": (50, 200, 230)}.items():
    got, quality, _ = detect_card(card(bgr))
    check(f"{letter} card detected (got {got}, quality {quality:.2f})", got == letter)
got, _, _ = detect_card(np.full((480, 320, 3), 90, np.uint8))
check("empty zone -> None", got is None)
two = card((30, 30, 210), box=(10, 100, 150, 380))
two[100:380, 170:310] = (200, 90, 40)
check("two different cards of equal size -> ambiguous None", detect_card(two)[0] is None)
check("tiny card ignored", detect_card(card((30, 30, 210), box=(100, 100, 120, 120)))[0] is None)

print("== tracker")
t = ZoneTracker(stable_frames=3, absent_frames=2)
out = [t.update("A", 0.8) for _ in range(3)]
check("answer sent after 3 stable frames", out[:2] == [None, None] and out[2] == ("A", 0.8))
check("holding the card sends nothing more", all(t.update("A", 0.8) is None for _ in range(10)))
t.update(None, 0); 
check("one empty frame does not re-arm", t.state == "WAITING_FOR_REMOVAL")
t.update("B", 0.5)
check("card reappearing resets the removal count", t.absent == 0)
t.update(None, 0); t.update(None, 0)
check("two empty frames re-arm", t.state == "ARMED")
t = ZoneTracker(stable_frames=3, absent_frames=2)
t.update("A", .8); t.update("B", .8); t.update("A", .8)
check("flicker between answers sends nothing", t.update("A", .8) is None and t.state == "DETECTING")
t.update(None, 0)
check("losing the card mid-detection restarts", t.history == [] and t.state == "ARMED")

print("\nRESULT:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
raise SystemExit(1 if fails else 0)
