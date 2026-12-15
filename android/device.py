"""Device I/O (root): screenshots, taps, holds and waits. Every action is logged.

System binaries are called by absolute path: Termux's PATH comes first and has its own `am`.
"""
import subprocess
import time

import cv2
import numpy as np

from triglav import files
from triglav.log import log

W, H = 720, 1920


def screenshot():
    """Current screen as a BGR image (raw screencap: much faster than PNG)."""
    data = subprocess.run(["/system/bin/screencap"], capture_output=True, check=True).stdout
    w, h = int.from_bytes(data[0:4], "little"), int.from_bytes(data[4:8], "little")
    px = np.frombuffer(data, np.uint8, w * h * 4, len(data) - w * h * 4).reshape(h, w, 4)
    return cv2.cvtColor(px, cv2.COLOR_RGBA2BGR)


def save_screenshot(path, img=None):
    ok, png = cv2.imencode(".png", screenshot() if img is None else img)
    files.write(path, png.tobytes())


def _input(*args):
    # Like the old shell scripts, a failed input command is logged, not fatal.
    rc = subprocess.run(["/system/bin/input", *map(str, args)]).returncode
    if rc:
        log(f"  input {' '.join(map(str, args))} failed (exit {rc})")


def tap(x, y, what=""):
    log(f"tap ({x}, {y}) {what}".rstrip())
    _input("tap", x, y)


def hold(x, y, ms, what=""):
    log(f"hold ({x}, {y}) {ms} ms {what}".rstrip())
    _input("swipe", x, y, x, y, ms)


def swipe(x1, y1, x2, y2, ms, what=""):
    log(f"swipe ({x1}, {y1}) -> ({x2}, {y2}) {ms} ms {what}".rstrip())
    _input("swipe", x1, y1, x2, y2, ms)


def pause(seconds, why=""):
    log(f"wait {seconds} s {why}".rstrip())
    time.sleep(seconds)


def check(what, fn, *args, **kwargs):
    """Take a screenshot, run fn(img, ...) on it, log and return the result."""
    log(f"screenshot -> {what}")
    result = fn(screenshot(), *args, **kwargs)
    log(f"  result: {result}")
    return result


def shell(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
