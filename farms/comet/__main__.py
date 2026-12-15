"""comet farm loop: lure the monsters at Gilbeez's door (grasslands01, floor "01") one fight at a
time until Char the Red Comet (red) is dead, open the chests, leave and come back for a new Char.
See AGENTS.md in this directory.

    sh android/bin/tg comet [N] [--slot S] [--leave] [--frames] [--ticket-any]   at most N red kills
                    (default 0: until stopped); S: save slot for the relogin when Kills is not 0 (1);
                    --leave: leave, heal and enter first (the red was killed already); --frames: save the
                    play area every 0.3 s while luring and fighting (comet_frames/); --ticket-any
                    (practice): any item from a chest opened with no free slot stands in for the ticket;
                    --to-gl1: only walk into Gilbeez's house, open his shop and start gl1

Needs wm size 720x1522. Start: anywhere on the route door <-> bridge (or outside), the pause menu
open. Walking is steered (nav: the finger held toward the target, the position from the
screenshots), no recordings. Every scene change saves the game: Kills is checked to be 0 before
each leave (else relogin and stop).
Full HP beats one red or three blues, never a red and a blue together. Every fight starts with full
HP at HOME (the door): walk to BRIDGE, wait there until a monster shows up (Seen: body colours, before
any HP bar), walk back to HOME and fight it. Monsters are also looked for while walking: one seen on
the way to the bridge turns back at once. None in BRIDGE_WAIT s (nor on the way back): leave and
enter (the monsters spawn again), then try again. A red and a blue at once (or HP < LOW_HP): leave,
heal, enter and try again. A blue killed: heal, open the chests, walk back to HOME and lure again.
The red killed (XP +RED_XP): heal, open the chests, check Kills is 0, leave, heal, enter.
Not back at HOME (no reference matches): leave and enter. A wanted item with no room: stop with its
item info left open; the Lunatic Ticket with no room: Disk #7 is swapped for it (ticket.py), then
to_shop.ev into Gilbeez's house, his shop opened and this process becomes gl1 (to find a Push
Button; with one in the inventory already: stop, the game paused).
`touch comet.stop` stops at the next check; `kill $(cat comet.pid)` stops now. Log: comet.log;
screenshots: comet_fight.png (a fight's first bars), comet_mixed.png, comet_fail.png.
"""
import math
import os
import sys
import threading
import time

import cv2
import numpy as np

from android import macro
from android.device import hold, pause, save_screenshot, screenshot, swipe, tap
from farms.comet import nav, ticket
from farms.comet.nav import BRIDGE, HOME, Nav
from triglav import actions, files, login, loot, loop, wanted
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import hp, hp_bars, inventory, stats

TAG = "comet"
STOP = "comet.stop"
BRIDGE_WAIT = 60  # s at the bridge for a monster to show up; none: walk back, leave and enter
# Held from the door (the character at actions.CHAR (360, 641)): into the black area on the left
# leaves the battlefield (to the scene with the HIRO grave); from there the black area on the right
# leads back in. Both verified 2026-12-26: the scene had changed 2 s after the hold.
LEAVE = (100, 641)
ENTER = (640, 641)
HOLD_MS = 3000
SCENE_WAIT = 2  # s after the hold until the new scene is up
# Which scene (scene()): the door has the black area on the left (x < ~200), the scene outside on
# the right (the bridge none). Strips (x0, y0, x1, y1) below the top overlay and above the HUD; dark: every
# channel < DARK_V, the strip is black from DARK_SHARE of it.
DOOR_DARK = (40, 150, 180, 1000)
OUTSIDE_DARK = (650, 220, 715, 1000)  # its black band is narrower (from x ~620); from y 220: below the "!" icon (only shown during events)
DARK_V = 30
DARK_SHARE = 0.85
SCENE_TIMEOUT = 4  # s for a scene to be recognised (a scene change fades)
LEAVE_TRIES = 2  # LEAVE holds (from HOME) until outside
ENTER_TRIES = 2
TOL_HOME = nav.TOL  # px from HOME: at the door
NEAR_HOME = 120  # px: after the walk back a monster may block the last steps; fight there
# Resume on the pause menu (opened with login.PAUSE).
RESUME = (360, 768)
RESUME_WAIT = 0.5
# Stats panel: readable PANEL_FADE s after the swipe (it fades in); PANEL_BADGE: its "THE PATH"
# badge (x0, y0, x1, y1), open if this share of it is yellow.
PANEL_FADE = 0.3
PANEL_BADGE = (500, 130, 660, 165)
PANEL_OPEN = 0.3

HP_FULL = 98  # a full bar reads 99%
HEAL_WAIT = 180  # s at most until the HP is full
LOW_HP = 10  # % in a fight (2 reads in a row): leave
# Monster HP bars: hp_bars.find looks down to y 1450, where the 720x1522 HUD (heart and lightning
# buttons, the character's own HP bar) is; monsters' bars are above BAR_MAX_Y.
BAR_MAX_Y = 1080
FIGHT_INTERVAL = 0.1  # s between screenshots (+0.2 s screenshot, +0.1 s Seen.look)
FIGHT_OVER = 3  # s without a bar after one was seen: the fight is over
LURE_WAIT = 30  # s after the walk back for a bar to show up; none: nothing followed
# Whose bar: the red monster's (Char) is a yellow fill with a yellow skull icon, a blue's a red
# fill with a red heart icon (2026-12-26, 16 frames: the other colour 0 px every time). Counted in
# the fill and the icon left of it (BAR_ICON px).
BAR_ICON = 40
CHAR_BOX = (300, 560, 420, 700)  # x0, y0, x1, y1: the character, left out of the body colours
# Monsters before a fight (no HP bar yet): they drop in from the top as a ball, land near the
# character (often at the bridge) and walk up. Their bodies in the play area MONSTER_AREA (the
# gazebo's red roof below the bridge is lower) without the character (CHAR_BOX), HSV:
# red (Char): H <= 12 or >= 170, S > 120, V > 80, a blob >= RED_PX (landed 1200-1500, two blobs);
# blue: H 90-110, S 40-160, V > 90, a blob >= BLUE_PX (landed 750-880, the falling ball 2600).
# Measured 2026-12-26 on 242 frames: without monsters red <= 426 (the red sign by the bridge),
# blue <= 46. Monster HP bars are red too (bright, V 184-203; bodies <= 177): the band around
# each bar (hp_bars.find) is left out, blobs wider than 2.5x their height are bars, red blobs
# need a median V < RED_MAX_V.
MONSTER_AREA = (40, 60, 720, 780)  # x0, y0, x1, y1
# Left out of MONSTER_AREA: the floor number (top left), the pause button and the "!" icon (top
# right). A monster falls in from the top: from y 60 its ball (~1000 px) is not cut in half.
HUD_BOXES = ((0, 0, 130, 110), (620, 0, 720, 200))
RED_PX = 600
BLUE_PX = 500
RED_MAX_V = 185
# A blue monster facing the camera shows a red-orange belly (blobs up to ~1230 px): blue (bars
# not left out) within 20 px of 8-41% of it; Char's red blobs have none (0%).
RED_NEAR_BLUE = 0.03
SEEN_READS = 2  # frames in a row with a colour: that monster is here
# XP of a kill (guide data): red 200 (not verified yet), blue 56 each, so three blues are 168.
RED_XP = 200
MAX_CHEST_DIST = 350  # px from the character: only the chests dropped at the door
MAX_CHEST_FAILS = 3
# After the ticket swap: from HOME (the corner the chests drop in) into Gilbeez's house, open his
# shop (as gl1 does) and go on with gl1 (this process becomes `python -m farms.gl1`).
TO_SHOP = "farms/comet/to_shop.ev"  # recorded 2027-01-02: one 8.9 s slide, ends inside the door
GILBEEZ = (600, 251)
GILBEEZ_MS = 3000
SHOP_WAIT = 5  # s after the hold until the trade screen is open
SHOP_TRIES = 2


class Frames:
    """--frames: a background thread saves a JPEG of the play area every interval s while a
    label is set (comet_frames/NNNN_<label>.jpg), to measure how the monsters look before a fight."""
    DIR = "comet_frames"

    def __init__(self, interval=0.3):
        self.label, self.n, self.interval = None, 0, interval
        os.makedirs(self.DIR, exist_ok=True)
        files.own(self.DIR)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            label = self.label
            if label:
                ok, jpg = cv2.imencode(".jpg", screenshot()[:1100], [cv2.IMWRITE_JPEG_QUALITY, 80])
                self.n += 1
                files.write(f"{self.DIR}/{self.n:04d}_{label}.jpg", jpg.tobytes())
            time.sleep(self.interval)


class NoFrames:
    label = None


class Stop(Exception):
    """Stop the farm (not a failure): pause the game."""


class Relogged(Exception):
    """Kills was not 0: logged in again, stop there."""


class ToGl1(Exception):
    """Gilbeez's shop is open: go on with gl1."""


def bars(img):
    return [b for b in hp_bars.find(img) if b[1] < BAR_MAX_Y]


def colour(img, bar):
    """('red' | 'blue', 'R<red px>/Y<yellow px>') of the monster whose bar (x, y, fill, width) this
    is: a yellow bar (skull) is the red monster's, a red bar (heart) a blue's."""
    x, y, fill, _ = bar
    roi = img[max(0, y - 15):y + 20, max(0, x - BAR_ICON):x + max(fill, 1)].astype(int)
    b, g, r = roi[..., 0], roi[..., 1], roi[..., 2]
    red = int(((r > 180) & (g < 90) & (b < 90)).sum())
    yellow = int(((r > 200) & (g > 160) & (b < 80)).sum())
    return ("red" if yellow > red else "blue"), f"R{red}/Y{yellow}"


def _blob(mask, max_v=None, v=None, near=None):
    """Largest blob (px) of mask that is not bar-shaped (and darker than max_v, and mostly not in
    near)."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    best = 0
    for i in range(1, n):
        area, w, h = st[i, cv2.CC_STAT_AREA], st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT]
        if area <= best or w >= 2.5 * h:
            continue
        if max_v is not None and np.median(v[lab == i]) >= max_v:
            continue
        if near is not None and near[lab == i].mean() >= RED_NEAR_BLUE:
            continue
        best = int(area)
    return best


def monsters(img, found):
    """(red px, blue px): the largest red and blue monster-body blobs (see MONSTER_AREA)."""
    x0, y0, x1, y1 = MONSTER_AREA
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    valid = np.ones(h.shape, bool)
    cx0, cy0, cx1, cy1 = CHAR_BOX
    valid[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0] = False
    for hx0, hy0, hx1, hy1 in HUD_BOXES:
        valid[max(0, hy0 - y0):max(0, hy1 - y0), max(0, hx0 - x0):max(0, hx1 - x0)] = False
    for bx, by, _, bw in found:
        valid[max(0, by - 25 - y0):max(0, by + 25 - y0), max(0, bx - 45 - x0):max(0, bx + bw + 5 - x0)] = False
    k = np.ones((5, 5), np.uint8)
    red = valid & ((h <= 12) | (h >= 170)) & (s > 120) & (v > 80)
    blue_all = (h >= 90) & (h <= 110) & (s > 40) & (s < 160) & (v > 90)
    red = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_OPEN, k)
    blue = cv2.morphologyEx((valid & blue_all).astype(np.uint8), cv2.MORPH_OPEN, k)
    # Blue around a red blob: also where a bar was left out (the belly is right under the bar).
    near = cv2.dilate(cv2.morphologyEx(blue_all.astype(np.uint8), cv2.MORPH_OPEN, k), np.ones((41, 41), np.uint8))
    return _blob(red, RED_MAX_V, v, near), _blob(blue)


class Seen:
    """Which monsters are here: a colour counts once it is in SEEN_READS frames in a row, from the
    bodies (monsters) or from under a bar (colour)."""

    def __init__(self):
        self.run = {"red": 0, "blue": 0}
        self.colours = set()
        self.now = set()  # colours in the last frame alone
        self.lock = threading.Lock()

    def look(self, img, found=None):
        """Update from a screenshot; returns (found bars, [(colour, share)] of the bars, text)."""
        with self.lock:
            return self._look(img, found)

    def _look(self, img, found):
        found = bars(img) if found is None else found
        kinds = [colour(img, b) for b in found]
        r, b = monsters(img, found)
        now = {k for k, _ in kinds}
        # A yellow and a red bar at once: fighting both right now, no second frame needed.
        if {"red", "blue"} <= now:
            self.colours |= now
            log(f"  red and blue bars at once")
        if r >= RED_PX:
            now.add("red")
        if b >= BLUE_PX:
            now.add("blue")
        self.now = now
        for c in self.run:
            self.run[c] = self.run[c] + 1 if c in now else 0
            if self.run[c] >= SEEN_READS and c not in self.colours:
                self.colours.add(c)
                log(f"  {c} monster here (red {r} px, blue {b} px)")
        return found, kinds, f"red {r} px, blue {b} px"

    @property
    def mixed(self):
        return {"red", "blue"} <= self.colours


def stopping():
    if loop.stop_requested(STOP):
        raise Stop("stop requested")


def panel_open(img):
    """The stats panel covers the whole screen (no monster can be seen meanwhile); its yellow
    "THE PATH" badge is only there while it is open (yellow share: open 0.74, map <= 0.05)."""
    x0, y0, x1, y1 = PANEL_BADGE
    roi = img[y0:y1, x0:x1].astype(int)
    b, g, r = roi[..., 0], roi[..., 1], roi[..., 2]
    return float(((r > 180) & (g > 140) & (b < 90)).mean()) >= PANEL_OPEN


def read_stats(tries=3):
    """(XP, Kills) from the stats panel with it open as briefly as possible: open, screenshot it
    twice, close it and pause right away, read both screenshots (OCR, slow) while paused, resume.
    Both reads must agree. The close tap is only made once the panel is seen open: on the map it
    would walk the character there."""
    for i in range(tries):
        swipe(*actions.STATS_SWIPE, "stats panel")
        pause(PANEL_FADE)
        shots = []
        deadline = time.time() + 1.5
        while len(shots) < 2 and time.time() < deadline:
            img = screenshot()
            if panel_open(img):
                shots.append(img)
        if not shots:
            log("  stats panel did not open")
            continue
        tap(*actions.STATS_CLOSE, "close stats panel")
        tap(*login.PAUSE, "pause (read the panel)")
        reads = [(stats.value(img), stats.value(img, "Kills")) for img in shots]
        log(f"  read {reads}")
        tap(*RESUME, "resume")
        pause(RESUME_WAIT)
        if panel_open(screenshot()):
            tap(*actions.STATS_CLOSE, "close stats panel (still open)")
        if len(reads) == 2 and reads[0] == reads[1] and None not in reads[0]:
            xp, kills = reads[0]
            log(f"  XP {xp}, Kills {kills}")
            return xp, kills
    raise actions.PanelError(f"stats panel not read ({tries} tries)")


def fight(wait, seen):
    """Watch the fight at the door. Returns 'over' (bars seen, then none for FIGHT_OVER s),
    'none' (no bar within wait s), 'mixed' (a red and a blue monster here, seen.mixed: also
    before any bar) or 'low' (HP < LOW_HP)."""
    start = time.time()
    last_bar = None
    low = 0
    first = True
    while True:
        img = screenshot()
        found, kinds, blobs = seen.look(img)
        pct = hp.hp(img)
        now = time.time()
        if found:
            if first:
                safely(save_screenshot, "comet_fight.png", img)
                first = False
            last_bar = now
            log(f"  HP {pct}% bars " + " ".join(
                f"{k}({s}) at ({x}, {y}) fill {f}/{w}" for (k, s), (x, y, f, w) in zip(kinds, found))
                + f"; {blobs}")
        if seen.mixed:
            safely(save_screenshot, "comet_mixed.png", img)
            return "mixed"
        low = low + 1 if pct < LOW_HP else 0
        if low >= 2:
            return "low"
        if last_bar is None and now - start > wait:
            return "none"
        if last_bar is not None and now - last_bar >= FIGHT_OVER:
            log(f"  no bar for {FIGHT_OVER} s, HP {pct}%")
            return "over"
        time.sleep(FIGHT_INTERVAL)


def heal(seen=None):
    """Stand still until the HP is full. Returns True, or False if a monster showed up (a bar or,
    with seen, its body)."""
    start = time.time()
    full = 0
    while time.time() - start < HEAL_WAIT:
        img = screenshot()
        found = bars(img)
        if seen is not None:
            seen.look(img, found)
        if found or (seen is not None and seen.colours):
            log("  a monster is here")
            return False
        pct = hp.hp(img)
        full = full + 1 if pct >= HP_FULL else 0
        if full >= 2:
            log(f"  HP {pct}% after {time.time() - start:.0f} s")
            return True
        time.sleep(0.5)
    raise RuntimeError(f"HP not full after {HEAL_WAIT} s")


def watch_bridge(seen):
    """At the bridge: wait until a monster shows up (True) or BRIDGE_WAIT s pass (False). One frame
    is enough to walk back: a falling monster may land on the character within ~0.5 s."""
    start = time.time()
    while time.time() - start < BRIDGE_WAIT:
        found, _, blobs = seen.look(screenshot())
        if seen.now or found:
            log(f"  at the bridge after {time.time() - start:.1f} s: {sorted(seen.now)}, "
                f"{len(found)} bar(s), {blobs}")
            return True
        time.sleep(FIGHT_INTERVAL)
    log(f"  nothing at the bridge in {BRIDGE_WAIT} s")
    return False


def _dark(img, box):
    x0, y0, x1, y1 = box
    return float((img[y0:y1, x0:x1].max(axis=2) < DARK_V).mean())


def scene(img):
    """'door' (black on the left), 'outside' (black on the right) or None (e.g. the bridge, a fade)."""
    left, right = _dark(img, DOOR_DARK), _dark(img, OUTSIDE_DARK)
    if left >= DARK_SHARE > right:
        return "door"
    if right >= DARK_SHARE > left:
        return "outside"
    return None


def wait_scene(timeout=SCENE_TIMEOUT):
    """The scene once recognised (None after timeout s)."""
    start = time.time()
    while True:
        img = screenshot()
        s = scene(img)
        if s or time.time() - start >= timeout:
            if s is None:
                log(f"  scene unknown (dark left {_dark(img, DOOR_DARK):.2f}, "
                    f"right {_dark(img, OUTSIDE_DARK):.2f})")
            return s
        time.sleep(0.3)


def check_kills(slot):
    """Every scene change saves the game: Kills must be 0 before leaving the battlefield, else
    log in again (the last save still has 0) and stop. Returns the XP."""
    xp, kills = read_stats()
    if kills != 0:
        save_screenshot("comet_fail.png")
        login.relogin(tap, slot)
        raise Relogged(f"Kills is {kills}, not 0: logged in again")
    return xp


def leave(nv, slot, checked=False):
    """Check Kills (unless checked just now), walk to HOME and hold LEAVE until the scene outside
    is recognised (an unknown scene never counts: ENTER would walk right inside the battlefield)."""
    if not checked:
        check_kills(slot)
    s = scene(screenshot())
    if s != "outside":
        nv.fix()
        nv.go(nv.route(HOME))
        for _ in range(LEAVE_TRIES):
            hold(*LEAVE, HOLD_MS, "leave the battlefield")
            pause(SCENE_WAIT)
            s = wait_scene()
            if s == "outside":
                break
    nv.set(None)
    if s != "outside":
        raise RuntimeError(f"not out of the battlefield after {LEAVE_TRIES} holds")


# Times the battlefield was entered: every entry spawns the monsters again (a new red too).
entries = 0


def enter(nv):
    """From the scene outside: hold ENTER until the door is recognised (entering puts the
    character at HOME)."""
    global entries
    entries += 1
    for _ in range(ENTER_TRIES):
        hold(*ENTER, HOLD_MS, "enter the battlefield")
        pause(SCENE_WAIT)
        s = wait_scene()
        if s == "door":
            nv.set(nav.SPAWN)
            return
        if s is None:
            raise RuntimeError("not at the door after entering")
    raise RuntimeError(f"still outside after {ENTER_TRIES} holds")


def ensure_door(nv, slot, near=TOL_HOME):
    """Walk back to HOME (every lure starts there): a fight, a monster blocking the way back or
    the chests leave the character elsewhere. Within near px counts. Out of the battlefield (walked
    too far: already saved): enter. Not found (no reference matches): leave and enter. Returns
    False if the scene changed (the monsters spawn again: lure from the start)."""
    if not nv.fix() and wait_scene() == "outside":
        log("  outside the battlefield (the game saved): enter again")
        enter(nv)
        return False
    for _ in range(2):
        if nv.dist(HOME) > near:
            nv.go(nv.route(HOME))
        if nv.fix() and nv.dist(HOME) <= near:
            return True
    if wait_scene() == "outside":
        log("  outside the battlefield (the game saved): enter again")
        enter(nv)
        return False
    log(f"  not back at the door: leave and enter")
    leave(nv, slot)
    enter(nv)
    return False


def heal_outside(nv, slot, checked=False):
    """Leave the battlefield (Kills checked first), heal there, come back to the door."""
    leave(nv, slot, checked)
    while not heal():
        pause(1, "(a bar outside: wait)")
    enter(nv)


def open_chests(ticket_any=False):
    """Open the chests near the character (handle_item: wanted taken, others discarded).
    Raises loot.InventoryFull (item info left open) for a wanted item without room.
    ticket_any (practice): any item from a chest opened with no free slot is wanted (and so
    raises InventoryFull), standing in for the Lunatic Ticket."""
    opened = fails = 0
    while fails < MAX_CHEST_FAILS:
        img = screenshot()
        if bars(img):
            log("  a monster is here: chests later")
            return False
        found = [c for c in actions.chests(img)
                 if math.hypot(c[0] - actions.CHAR[0], c[1] - actions.CHAR[1]) <= MAX_CHEST_DIST]
        log("  chests: " + (" ".join(f"({x}, {y}) {s}" for x, y, s in found) or "none"))
        if not found:
            break
        x, y, s = found[0]
        free = loot.free_slots(img)
        judge = wanted.judge
        if ticket_any and free <= 0:
            judge = lambda name, desc: (True, "stands in for the ticket (--ticket-any)", False)
        # Room is only checked for a wanted item: anything else is discarded.
        # No deleting for room: a ticket must find the inventory full (ticket.swap: Disk #7 goes).
        _, ok = loot.open_chest(TAG, x, y, free, f"chest ({s})", spare=1, judge=judge,
                                delete=False)
        opened, fails = (opened + 1, 0) if ok else (opened, fails + 1)
    log(f"opened {opened} chest(s)")
    return True


def to_shop(nv, slot):
    """Walk into Gilbeez's house and open his shop (gl1's start). Entering the house saves the
    game: Kills is checked first."""
    step("shop", "into Gilbeez's house")
    check_kills(slot)
    # Not back at HOME means ensure_door left and entered: the monsters (a red too) are back.
    if not ensure_door(nv, slot):
        raise RuntimeError("the scene changed before the walk to the shop (monsters respawned)")
    macro.play(TO_SHOP, "into Gilbeez's house")
    for _ in range(SHOP_TRIES):
        hold(*GILBEEZ, GILBEEZ_MS, "Gilbeez")
        opened, _ = loot.wait_until(SHOP_WAIT, "trade screen", inventory.vendor_open, 0.5)
        if opened:
            raise ToGl1("Gilbeez's shop is open")
    save_screenshot("comet_fail.png")
    raise RuntimeError(f"trade screen not open after {SHOP_TRIES} holds")


def run(n, slot, leave_first=False, frames=NoFrames(), ticket_any=False, gl1_only=False):
    nv = Nav()
    tap(*RESUME, "resume")
    pause(1, "for the game to resume")
    if gl1_only:
        to_shop(nv, slot)
    if leave_first:
        step("0", "leave first (the red is dead)")
        heal_outside(nv, slot)
    reds = rounds = 0
    red_dead = None  # `entries` when the red was killed: dead until the next entry
    # `entries` when a fight with the red ended ("over"): the XP alone is not enough, it is only
    # read after the fights that reach the chests, so blues of other fights add up (once +456).
    red_fought = None
    xp, kills = read_stats()
    while not n or reds < n:
        rounds += 1
        step(f"{reds + 1}.{rounds}", "heal at the door")
        stopping()
        frames.label = f"r{rounds}_heal"
        seen = Seen()
        if not ensure_door(nv, slot):
            continue
        if heal(seen):
            stopping()
            step(f"{reds + 1}.{rounds}", "lure")
            frames.label = f"r{rounds}_bridge"

            def spot(img):
                found, _, blobs = seen.look(img)
                if seen.now or found:
                    log(f"  while walking: {sorted(seen.now)}, {len(found)} bar(s), {blobs}")
                    return True
                return False

            came = nv.go(nv.route(BRIDGE), spot, nav.BRIDGE_TOL) == "stopped"
            if not came:
                frames.label = f"r{rounds}_wait"
                came = watch_bridge(seen)
            frames.label = f"r{rounds}_back"
            back_hit = []

            def watch(img):
                found, _, _ = seen.look(img)
                if (seen.now or found) and not back_hit:
                    back_hit.append(True)
                    log(f"  while walking back: {sorted(seen.now)}, {len(found)} bar(s)")
                return False

            nv.go(nv.route(HOME), watch)
            if not ensure_door(nv, slot, NEAR_HOME):
                frames.label = None
                continue
            if not came and not back_hit:
                frames.label = None
                step(f"{reds + 1}.{rounds}", "nothing came: leave and enter (respawn)")
                heal_outside(nv, slot)
                continue
        frames.label = f"r{rounds}_fight"
        result = "mixed" if seen.mixed else fight(LURE_WAIT, seen)
        frames.label = None
        log(f"fight: {result} (monsters: {', '.join(sorted(seen.colours)) or '?'})")
        if result == "none":
            continue
        if result in ("mixed", "low"):
            heal_outside(nv, slot)
            continue
        if "red" in seen.colours:
            red_fought = entries
        # Another monster may come while the chests are opened: only with full HP.
        step(f"{reds + 1}.{rounds}", "heal before the chests")
        if not heal(Seen()):
            continue
        # Before the chests: only the red (Char) drops the ticket, and walking to the shop with
        # the red alive could get the character killed. Its XP tells it is dead.
        new_xp = check_kills(slot)
        gained = None if xp is None or new_xp is None else new_xp - xp
        log(f"XP +{gained}, Kills 0")
        xp = new_xp
        if (gained is not None and gained >= RED_XP and red_fought == entries
                and red_dead != entries):
            reds += 1
            red_dead = entries
            log(f"=== red killed ({reds})")
        red = red_dead == entries
        try:
            if not open_chests(ticket_any and red):
                continue
        except loot.InventoryFull as e:
            if not (red and (ticket_any or ticket.is_ticket(e.name))):
                if ticket.is_ticket(e.name):
                    log("  a ticket, but the red is not known dead: not swapped")
                raise
            got = ticket.swap(e.name or "?", (lambda _: True) if ticket_any else ticket.is_ticket)
            if ticket.push_buttons(screenshot()):
                raise Stop(f"{got} taken and a Push Button in the inventory: ready for Skull Wheels")
            log(f"=== {got} taken and locked, Disk #8 locked, no Push Button: on to gl1")
            to_shop(nv, slot)
        if red:
            heal_outside(nv, slot)
            xp, _ = read_stats()
    set_step("-"); log(f"=== done ({reds} red kill(s))")


def main():
    set_file("comet.log")
    a = sys.argv[1:]
    slot = 1
    if "--slot" in a:
        i = a.index("--slot")
        slot = int(a[i + 1])
        del a[i:i + 2]
    leave_first = "--leave" in a
    if leave_first:
        a.remove("--leave")
    record = "--frames" in a
    if record:
        a.remove("--frames")
    ticket_any = "--ticket-any" in a
    if ticket_any:
        a.remove("--ticket-any")
    gl1_only = "--to-gl1" in a
    if gl1_only:
        a.remove("--to-gl1")
    n = int(a[0]) if a else 0
    loop.catch_signals()
    gl1 = False
    with loop.pidfile("comet.pid"):
        try:
            run(n, slot, leave_first, Frames() if record else NoFrames(), ticket_any, gl1_only)
            tap(*login.PAUSE, "pause")
        except Stop as e:
            set_step("-"); log(f"=== stopped: {e}")
            tap(*login.PAUSE, "pause")
        except Relogged as e:
            set_step("-"); log(f"=== {e}")
            return 2
        except ToGl1 as e:
            set_step("-"); log(f"=== {e}: starting gl1 (gl1.log)")
            gl1 = True
        except loot.InventoryFull as e:
            set_step("-"); log(f"=== {e}")
            return 3
        except ticket.Failed as e:
            set_step("-"); log(f"=== ticket swap failed: {e}")
            safely(save_screenshot, "comet_fail.png")
            return 4
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except Exception:
            log_exception()
            safely(save_screenshot, "comet_fail.png")
            safely(tap, *login.PAUSE, "pause")
            return 1
    if gl1:
        # Farms do not import each other: this process becomes gl1 (same environment, see
        # android/bin/tg; the buzzer goes on once gl1 exits).
        os.execv(sys.executable, [sys.executable, "-m", "farms.gl1"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
