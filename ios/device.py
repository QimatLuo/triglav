"""iPhone device I/O through the pod (ios/screen.py serve): screenshots and fixed-point touches
(tap, hold, swipe; WDA, one request each), the iOS counterpart of android.device. Runs in a container
in the pod (./ios/run.sh), so the pod is at 127.0.0.1:8090. Recorded routes are not played through
WDA (it drops the time while no finger is down, and each request drifts 0.5-1 s).

Coordinates are iPhone screenshot pixels (1170x2532); tap_ui takes Android 720x1522 ones.
"""
import os
import urllib.request

import cv2
import numpy as np

from triglav import files
from triglav.log import log

POD = os.getenv("IOS_POD", "http://127.0.0.1:8090")
W, H = 1170, 2532


def _get(path, timeout=60):
    with urllib.request.urlopen(POD + path, timeout=timeout) as r:
        return r.read()


def raw_screenshot():
    """Current screen as a BGR image, 1170x2532 (the PNG is 16-bit; IMREAD_COLOR makes it 8-bit)."""
    return cv2.imdecode(np.frombuffer(_get("/screen.png"), np.uint8), cv2.IMREAD_COLOR)


def screenshot():
    """Current screen in the Android 720x1522 layout (drop the top screen margin, scale down), so
    triglav.vision works on it unchanged."""
    img = raw_screenshot()
    return cv2.resize(img[UI_DY:], (720, 1522), interpolation=cv2.INTER_AREA)


def save_screenshot(path, img=None):
    ok, png = cv2.imencode(".png", screenshot() if img is None else img)
    files.write(path, png.tobytes())


def _path(pts):
    _get("/path?p=" + ";".join(f"{a},{b},{c}" for a, b, c in pts), timeout=60 + pts[-1][0] / 1000)


def tap(x, y, what=""):
    log(f"tap ({x}, {y}) {what}".rstrip())
    _path([(0, x, y), (50, x, y)])


def hold(x, y, ms, what=""):
    log(f"hold ({x}, {y}) {ms} ms {what}".rstrip())
    _path([(0, x, y), (ms, x, y)])


def swipe(x1, y1, x2, y2, ms, what=""):
    log(f"swipe ({x1}, {y1}) -> ({x2}, {y2}) {ms} ms {what}".rstrip())
    _path([(0, x1, y1), (ms, x2, y2)])


# The iPhone draws the UI like an Android at wm size 720x1522, 1170/720 times bigger, pushed down by
# its top screen margin (measured: every UI element +-1 px; the game world is pushed down 135 px).
SCALE = 1170 / 720
UI_DY = 58


def ui(x, y):
    """Android 720x1522 input coordinates of a UI element -> iPhone screenshot pixels."""
    return round(x * SCALE), round(y * SCALE + UI_DY)


def tap_ui(x, y, what=""):
    """tap() with Android 720x1522 coordinates (shared code such as triglav.login)."""
    tap(*ui(x, y), what)


def hold_ui(x, y, ms, what=""):
    hold(*ui(x, y), ms, what)


def swipe_ui(x1, y1, x2, y2, ms, what=""):
    swipe(*ui(x1, y1), *ui(x2, y2), ms, what)
