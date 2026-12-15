"""How much the map moved between two screenshots: monsters walking, the camera following the
character. Used to wait until no monster is moving any more (they are dead) before opening chests.

`changed(a, b)` is the fraction of the map area (below the top HUD, above the inventory, right of
the ||| handle) whose brightness changed by more than PIX_DIFF; the screenshots are shrunk by
SCALE and blurred first, so noise and tiny animations do not count.

CLI: sh android/bin/tg triglav.vision.motion [SECONDS (10) [GAP (1)]]   prints changed() between
screenshots GAP s apart for SECONDS, then min/median/max: use it to tune STILL.
"""
import sys
import time

import cv2
import numpy as np

# x0, y0, x1, y1: the map, above the heart/lightning buttons (720x1522; 720x1920 was y 150-1450)
ROI = (60, 150, 720, 1050)
# The character's idle animation (it stays at actions.CHAR on screen) is not monster movement.
CHAR_BOX = (290, 581, 420, 691)
SCALE = 4
PIX_DIFF = 25
# changed() of screenshots 1 s apart (actions.wait_still), 26F: no monster <= 0.0016; a slowly
# walking monster 0.004-0.009 already at 0.2 s apart.
STILL = 0.003


def _prep(img):
    x0, y0, x1, y1 = ROI
    g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=1 / SCALE, fy=1 / SCALE, interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(g, (3, 3), 0)


def changed(a, b, ignore=()):
    """ignore: more (x0, y0, x1, y1) screen boxes that do not count (e.g. a monster that never
    dies); the fraction is still of the whole map area."""
    d = cv2.absdiff(_prep(a), _prep(b)) > PIX_DIFF
    for box in (CHAR_BOX, *ignore):
        x0, y0, x1, y1 = (max(0, (v - o) // SCALE) for v, o in zip(box, ROI[:2] * 2))
        d[y0:y1, x0:x1] = False
    return float(np.count_nonzero(d)) / d.size


def main():
    from android.device import screenshot
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10
    gap = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    prev, vals = screenshot(), []
    end = time.time() + seconds
    while time.time() < end:
        time.sleep(gap)
        img = screenshot()
        v = changed(prev, img)
        vals.append(v)
        print(f"{time.strftime('%H:%M:%S')} {v:.4f}{'' if v <= STILL else '  moving'}", flush=True)
        prev = img
    if vals:
        print(f"min {min(vals):.4f}  median {float(np.median(vals)):.4f}  max {max(vals):.4f}")


if __name__ == "__main__":
    main()
