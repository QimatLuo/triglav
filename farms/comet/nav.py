"""Walking at the comet battlefield without recordings: the finger (android.finger) is held toward
the target and moved every frame, the character's position comes from the screenshots.

Positions are map px relative to DOOR (where the old back.ev recording ended); x right, y down,
like the screen. The camera follows the character (always at actions.CHAR), so:
- odometry: the map's shift between two screenshots (cv2.phaseCorrelate) is the character's move;
- fix: an absolute position from the reference screenshots (templates/*.jpg, grey, half size, the
  play area y PLAY_Y0..PLAY_Y1) at known positions; the best match wins if it is clear enough.
Measured 2026-12-27: door -> bridge (740, -271) and back the same; walking ~0.17 s per frame,
odometry response 0.5-0.7 (a scene change < 0.1); fixes 0.6+ on the route, 0.3 some 500 px off it.
"""
import math
import time

import cv2
import numpy as np

from android.device import screenshot
from android.finger import Finger
from triglav.log import log

PLAY_Y0, PLAY_Y1 = 120, 1000
SCALE = 2  # the references are half size
REFS = (("farms/comet/templates/door.jpg", (0, 0)),
        ("farms/comet/templates/mid.jpg", (439, -208)),
        ("farms/comet/templates/bridge.jpg", (740, -271)))
SPAWN = (41, -53)  # where entering the battlefield puts the character
# Where fights start: right of SPAWN, so that sliding on after a walk never reaches the exit (left of
# the door, around x 0: walking to SPAWN, and a 0.5 s walk left from x ~340, left the battlefield
# on 2026-12-27).
HOME = (110, -20)
TURN = (123, 0)  # the route door <-> bridge bends here (a straight line runs into the cliff)
BRIDGE = (740, -271)
# A walk is one touch that never lets go until the end: down where no monster can be (a touch down on
# a monster attacks it, and a kill counts in Kills; next to a chest it opens the chest and the
# slide does nothing): on the river below the character or in the black void by the door
# (safe_point), then a quick slide (SLIDE_STEPS) to REACH px from the character's feet toward the
# target, steered while held, lifted when the target is closer than COAST frames' walk + LEAD (the
# character slides on 50-100 px after the lift: 2026-12-27, held 0.5 s it walked 267 px). Sliding
# over a monster does not attack it.
CHAR = (360, 641)
FEET = (360, 678)  # the character's feet: the fallback touch down (no river nor void found)
# safe_point: water (HSV H 80-100, S >= 60, V <= 75; its glints closed) or void (V < 20) in
# SAFE_AREA (x0, y0, x1, y1), SAFE_MARGIN px inside, the nearest to SAFE_AT. 2026-12-27: every
# recorded frame door -> bridge -> door had water at SAFE_AT (360, 950) itself.
SAFE_AREA = (0, 450, 720, 1090)
SAFE_AT = (360, 950)
SAFE_MARGIN = 12
REACH = 220
SLIDE_STEPS = 5
SLIDE_S = 0.02
COAST = 3  # 2 slid 65 px past HOME toward the exit
LEAD = 10
SETTLE = 2  # s at most for the character to stop after the finger is lifted
STILL_PX = 4  # px per frame: standing still
TOL = 70  # px: arrived (HOME; the bridge is BRIDGE_TOL)
BRIDGE_TOL = 120  # only "at the bridge" matters
DETOUR = 120
DETOUR_DEG = 70
WAY_TOL = 50  # a waypoint (TURN): passing near it keeps clear of the cliff
FIX_MIN = 0.2  # fix response: below that the screen matches no reference (e.g. outside: 0.02)
ODO_MIN = 0.2  # odometry response: below that the screen changed (scene change, panel)
STALL = 1.5  # s without moving STALL_PX: blocked (a wall, a monster)
STALL_PX = 15
SPEED = 150  # px/s, a low bound for the timeout (measured ~280)
TRIES = 3


def gray(img):
    g = cv2.cvtColor(img[PLAY_Y0:PLAY_Y1], cv2.COLOR_BGR2GRAY)
    return cv2.resize(g, (g.shape[1] // SCALE, g.shape[0] // SCALE), interpolation=cv2.INTER_AREA).astype(np.float32)


def safe_point(img):
    """Where a touch can go down without hitting a monster or a chest (see SAFE_AREA)."""
    x0, y0, x1, y1 = SAFE_AREA
    h, s, v = cv2.split(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV))
    m = (((h >= 80) & (h <= 100) & (s >= 60) & (v <= 75)) | (v < 20)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    m = cv2.erode(m, np.ones((2 * SAFE_MARGIN + 1,) * 2, np.uint8))
    ys, xs = np.nonzero(m)
    if not len(xs):
        return None
    i = np.argmin((xs + x0 - SAFE_AT[0]) ** 2 + (ys + y0 - SAFE_AT[1]) ** 2)
    return int(xs[i] + x0), int(ys[i] + y0)


class Nav:
    def __init__(self):
        self.refs = []
        for path, at in REFS:
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                raise FileNotFoundError(path)
            self.refs.append((img.astype(np.float32), at))
        self.pos = None  # np.array (x, y) or None: unknown
        self.prev = None

    def fix(self, img=None):
        """Set pos from the references; False if none matches (pos unchanged)."""
        g = gray(screenshot() if img is None else img)
        best = None
        for ref, (rx, ry) in self.refs:
            (dx, dy), r = cv2.phaseCorrelate(ref, g)
            if best is None or r > best[1]:
                best = (np.array([rx - SCALE * dx, ry - SCALE * dy]), r)
        self.prev = g
        if best[1] < FIX_MIN:
            log(f"  position unknown (best {best[1]:.2f})")
            return False
        self.pos = best[0]
        log(f"  at ({self.pos[0]:+.0f}, {self.pos[1]:+.0f}) ({best[1]:.2f})")
        return True

    def set(self, at):
        self.pos = np.array(at, float)
        self.prev = None

    def _track(self, img):
        """Odometry from the previous frame; returns how far the map moved (px)."""
        g = gray(img)
        moved = 0
        if self.prev is not None and self.pos is not None:
            (dx, dy), r = cv2.phaseCorrelate(self.prev, g)
            if r >= ODO_MIN:
                self.pos = self.pos - (SCALE * dx, SCALE * dy)
                moved = SCALE * math.hypot(dx, dy)
        self.prev = g
        return moved

    def dist(self, target):
        return math.inf if self.pos is None else math.hypot(target[0] - self.pos[0], target[1] - self.pos[1])

    def _frame(self, on_frame):
        img = screenshot()
        moved = self._track(img)
        return moved, bool(on_frame and on_frame(img))

    def settle(self, on_frame=None):
        """Wait until the character stands still (it walks on after the finger is lifted).
        Returns True if on_frame asked to stop."""
        start, still = time.time(), 0
        while time.time() - start < SETTLE:
            moved, stop = self._frame(on_frame)
            if stop:
                return True
            still = still + 1 if moved < STILL_PX else 0
            if still >= 2:
                break
        return False

    def walk(self, target, on_frame=None, tol=TOL, through=False):
        """One touch toward target (see FEET) until it is within tol (through: a waypoint, no
        wait for the character to stop). Returns 'arrived', 'stalled', 'timeout', 'stopped'
        (on_frame(img) returned True) or 'lost' (pos unknown)."""
        if self.pos is None:
            return "lost"
        start = time.time()
        timeout = 2 + self.dist(target) / SPEED
        hist = [(start, self.pos.copy())]
        why, coast = "timeout", 0

        def toward():
            rx, ry = target[0] - self.pos[0], target[1] - self.pos[1]
            d = max(math.hypot(rx, ry), 1)
            return FEET[0] + REACH * rx / d, FEET[1] + REACH * ry / d

        if self.dist(target) < tol:
            why = "arrived"
        else:
            down = safe_point(screenshot())
            if down is None:
                log("  no river nor void to touch down on: on the feet")
                down = FEET
            with Finger() as f:
                f.at(*down)
                fx, fy = toward()
                for i in range(1, SLIDE_STEPS + 1):
                    time.sleep(SLIDE_S)
                    f.at(down[0] + (fx - down[0]) * i / SLIDE_STEPS, down[1] + (fy - down[1]) * i / SLIDE_STEPS)
                while time.time() - start < timeout:
                    if self.dist(target) < tol + coast:
                        why = "arrived"
                        break
                    f.at(*toward())
                    _, stop = self._frame(on_frame)
                    now = time.time()
                    coast = COAST * np.hypot(*(self.pos - hist[-1][1])) + LEAD
                    hist.append((now, self.pos.copy()))
                    old = [p for t, p in hist if t <= now - STALL]
                    if stop:
                        why = "stopped"
                        break
                    if old and np.hypot(*(self.pos - old[-1])) < STALL_PX:
                        why = "stalled"
                        break
            if not through and why != "stopped" and self.settle(on_frame):
                why = "stopped"
        log(f"  walk to {target}: {why} at ({self.pos[0]:+.0f}, {self.pos[1]:+.0f}) in {time.time() - start:.1f} s")
        return why

    def detour(self, target, side):
        """Blocked (a chest, a monster, the cliff): step DETOUR px aside, DETOUR_DEG off the way to
        target (side 1 or -1)."""
        a = math.atan2(target[1] - self.pos[1], target[0] - self.pos[0]) + side * math.radians(DETOUR_DEG)
        aside = (self.pos[0] + DETOUR * math.cos(a), self.pos[1] + DETOUR * math.sin(a))
        log(f"  blocked: step aside to ({aside[0]:+.0f}, {aside[1]:+.0f})")
        return self.walk(aside, tol=DETOUR / 3)

    def go(self, points, on_frame=None, tol=TOL):
        """Walk through the waypoints to the last point, fixing the position before each leg and
        after the last one (walking again if not there yet, up to TRIES; stepping aside first if
        blocked). Returns 'arrived', 'stopped' (on_frame), 'lost' (no fix nor odometry) or the last
        walk's result."""
        *ways, last = points
        why = "arrived"
        for i in range(len(ways) + TRIES):
            p, through = (ways[i], True) if i < len(ways) else (last, False)
            self.fix()
            if not through and self.dist(last) < tol:
                return "arrived"
            why = self.walk(p, on_frame, WAY_TOL if through else tol, through)
            if why in ("stopped", "lost"):
                return why
            if why == "stalled":
                self.detour(p, 1 if i % 2 == 0 else -1)
                if through:
                    why = self.walk(p, on_frame, WAY_TOL, through)
        self.fix()
        return "arrived" if self.dist(last) < tol else why

    def route(self, target):
        """The waypoints to target along the route (through TURN when crossing it)."""
        if self.pos is None:
            return [target]
        here_right = self.pos[0] > TURN[0] + TOL
        there_right = target[0] > TURN[0] + TOL
        return [TURN, target] if here_right != there_right else [target]
