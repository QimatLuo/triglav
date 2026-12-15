"""Game actions shared by the farms. Coordinates are input/screencap coordinates at wm size 720x1522:
the map is centered (720x1920 minus 199 px), the bottom UI anchored to the bottom (minus 398 px)."""
import time

import cv2
import numpy as np

from android.device import pause, screenshot, swipe, tap
from .log import log
from .vision import motion, stats, template

CHAR = (360, 641)  # the camera follows the character, so it stays here on screen
# Taps at the left edge (x~30, the ||| handle) are ignored and the top/bottom are HUD.
CHEST_ROI = (60, 120, 660, 1050)
CHEST = "templates/chest.png"
LOOT = (360, 1135)  # loot popup after a chest opens
TAKE = (360, 1180)  # "take" on the item info overlay
# Trash on the item info overlay (greyed out for keys). On the plain map this is the lightning
# skill button: only tap it while the item info overlay is open.
DISCARD = (613, 1180)
EMPTY = (360, 800)  # closes the item info overlay without taking the item
SELL = (360, 1175)  # sell button in the trade screen's item detail
LOCK = (506, 200)  # lock toggle in the trade screen's item detail
# "Gold" label on the trade screen's Gold bar: closes the item detail. The shop list reaches down
# to the Gold bar, so there is no empty space left to tap.
CLOSE_DETAIL = (100, 1188)
BACK = (52, 80)  # leaves the trade screen
# Stats side panel: swipe right from the ||| handle opens it (it stays open after the release),
# a tap anywhere on it closes it (the character does not walk there). 720x1522: the handle is at
# y 668-735; the inventory starts at y 1230, below the panel. A 100 ms swipe is often missed
# (the game sees the touch only after it has left the handle), so it is slower.
STATS_SWIPE = (15, 701, 500, 701, 300)
STATS_CLOSE = (360, 950)
# camera_shift: the map area below the top HUD and the pointer-location bar, right of the |||
# handle. A missed swipe is retried only if the map moved at most STILL_PX.
SHIFT_ROI = (60, 150, 720, 1050)
SHIFT_MIN_RESPONSE = 0.1
STILL_PX = 3


class PanelError(Exception):
    pass


def camera_offset(a, b):
    """(dx, dy) px the map content moved on screen from screenshot a to b (positive: right/down;
    the camera follows the character, so the character walked the other way), or None if the two
    do not line up (e.g. a different screen). A spot at (x, y) in a is at (x + dx, y + dy) in b."""
    x0, y0, x1, y1 = SHIFT_ROI
    ga, gb = (cv2.cvtColor(i[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32) for i in (a, b))
    (dx, dy), response = cv2.phaseCorrelate(ga, gb)
    if response < SHIFT_MIN_RESPONSE:
        return None
    return float(dx), float(dy)


def camera_shift(a, b):
    """How far (px) the map moved between two screenshots; the camera follows the character, so
    ~0 means it did not walk. inf if the two do not line up (e.g. a different screen)."""
    d = camera_offset(a, b)
    return float("inf") if d is None else float(np.hypot(*d))


def settle(timeout=3):
    """Wait until the camera has caught up with the character (it keeps sliding for a moment
    after a walk); returns the last screenshot."""
    prev = screenshot()
    deadline = time.time() + timeout
    while time.time() < deadline:
        img = screenshot()
        shift = camera_shift(prev, img)
        if shift <= STILL_PX:
            return img
        log(f"  camera still moving ({shift:.1f} px)")
        prev = img
    return prev


def _wait_stats(seconds):
    """Read the stats panel's XP until it shows up; (xp or None, last screenshot)."""
    deadline = time.time() + seconds
    while True:
        img = screenshot()
        xp = stats.value(img)
        if xp is not None or time.time() > deadline:
            return xp, img


def open_stats(tries=3, wait=5):
    """Open the stats panel; returns its XP. A swipe the game misses (e.g. right after entering
    a floor) may walk the character instead, so it is retried only if the map did not move.
    The swipe waits for the camera to stop first: a still-sliding camera would look like a walk.
    The panel usually reads ~1.5 s after the swipe but sometimes only after ~3.5 s (gl1 log
    2026-12-28; with a 2 s wait, three slow opens in a row stopped the farm with the panel open)."""
    for i in range(tries):
        before = settle()
        swipe(*STATS_SWIPE, "stats panel")
        xp, img = _wait_stats(wait)
        if xp is not None:
            log(f"  XP {xp}")
            return xp
        shift = camera_shift(before, img)
        log(f"  stats panel did not open; map moved {shift:.1f} px")
        if shift > STILL_PX:
            raise PanelError(f"stats panel did not open and the character moved ({shift:.1f} px)")
    raise PanelError(f"stats panel did not open ({tries} swipes)")


def close_stats(tries=3, wait=2):
    for _ in range(tries):
        tap(*STATS_CLOSE, "close stats panel")
        deadline = time.time() + wait
        while time.time() < deadline:
            if not stats.is_open(screenshot()):
                return
    raise PanelError("stats panel did not close")


def read_xp():
    """XP before a fight: open the stats panel, read until two reads agree, close it."""
    xp = open_stats()
    for _ in range(10):
        again = stats.value(screenshot())
        if again == xp:
            break
        xp = again
    else:
        raise PanelError(f"XP reads do not agree (last {xp})")
    close_stats()
    log(f"XP before the fight: {xp}")
    return xp


def wait_xp(target, timeout, checks=2, interval=0.5, most=None):
    """Keep the stats panel open (it updates live) until the XP has been >= target for `checks`
    reads in a row (a misread must not end the fight), then close it and return the XP.
    Reads above `most` (the XP once every monster is dead) are misreads (e.g. 963 read as 9263)
    and do not count. On timeout returns None with the panel left open (it shows up on a failure
    screenshot)."""
    open_stats()
    deadline = time.time() + timeout
    hits = 0
    last = None
    while True:
        xp = stats.value(screenshot())
        misread = xp is not None and most is not None and xp > most
        if xp != last:
            log(f"  XP {xp} (want {target}{f', misread: max {most}' if misread else ''})")
            last = xp
        if misread:
            xp = None
        hits = hits + 1 if xp is not None and xp >= target else 0
        if hits >= checks:
            break
        # A read at the target right at the deadline still gets its confirming reads.
        if time.time() > deadline and not hits:
            return None
        time.sleep(interval)
    close_stats()
    return xp


def read_kills():
    """Open the stats panel and read Kills until two reads agree. The panel is left open (the
    caller closes it, or leaves it on a failure screenshot)."""
    open_stats()
    kills = None
    for _ in range(10):
        k = stats.value(screenshot(), "Kills")
        if k is not None and k == kills:
            log(f"  Kills {kills}")
            return kills
        kills = k
    raise PanelError(f"Kills reads do not agree (last {kills})")


def check_no_kills():
    """Before leaving a floor of a 0-kill character: Kills must still be 0 (DR reflection kills
    do not count). Otherwise PanelError with the panel left open (it shows up on the failure
    screenshot)."""
    kills = read_kills()
    if kills != 0:
        raise PanelError(f"Kills is {kills}, not 0: not leaving")
    close_stats()


def wait_still(timeout, checks=5, gap=1.0, on_frame=None, still=motion.STILL, ignore=()):
    """Wait until the map has not moved (motion.changed of screenshots gap s apart at most
    `still`) for `checks` comparisons in a row: no monster is moving and the character
    stands still. Returns the seconds waited, None on timeout. on_frame(img) is called with every
    screenshot (e.g. to watch the HP; it may raise to stop waiting). ignore: screen boxes left
    out (motion.changed)."""
    start = time.time()
    prev = screenshot()
    if on_frame:
        on_frame(prev)
    quiet = 0
    while quiet < checks:
        if time.time() - start > timeout:
            return None
        time.sleep(gap)
        img = screenshot()
        if on_frame:
            on_frame(img)
        v = motion.changed(prev, img, ignore)
        prev = img
        quiet = quiet + 1 if v <= still else 0
        log(f"  motion {v:.4f} ({quiet}/{checks} still)")
    return time.time() - start


def nearest_chest(img, skip_red=False):
    """(x, y, score) of the closed chest nearest the character, or None."""
    m = template.find(img, CHEST, max_matches=20, roi=CHEST_ROI, skip_red=skip_red, nearest=CHAR)
    return m[0] if m else None


def chests(img, skip_red=False):
    """[(x, y, score)] of the closed chests on screen, nearest the character first."""
    m = template.find(img, CHEST, max_matches=20, roi=CHEST_ROI, skip_red=skip_red)
    return sorted(m, key=lambda c: (c[0] - CHAR[0]) ** 2 + (c[1] - CHAR[1]) ** 2)


def leave_shop(sold):
    if sold:
        pause(0.2, "(let the last sale finish)")
    tap(*BACK, "back")
    pause(0.5)
