"""uw7 farm loop: hunt for an item with Damage Reflection in the chests of uw7. See AGENTS.md
in this directory. Start (and end) state: standing at the uw7 entrance.

    sh android/bin/tg uw7 [N]      at most N rounds (default: until the inventory is full)

Each round: check that the screen shows the uw7 entrance (fail otherwise), wait until the HP is at
least HP_FULL %, read the XP on the
stats panel, play route.ev (a big circle around the star circle to
the back of the room), open the stats panel again and wait until the XP has grown by XP_BOSS
(the boss, killed by DR reflection, is dead; reflection kills do not count as Kills), open
every chest that is safe (not on or
behind the star circle), take wanted items (the shared list in triglav/wanted.py) and discard
the rest, walk to below the gold pile by the back wall, check on the stats panel that Kills is
still 0 (fail without leaving otherwise), play exit.ev (leave uw7 and enter it again). Before
each chest and each walk home it stays put until the HP stops changing (a small monster
attacking). Prints "found <name>: <description>" per item taken. When the inventory is full the
loop stops right away (exit 0, uw7_full.png); if that happens with a wanted item still in the
chest, its item info is left open.
`touch uw7.stop` finishes the current round and stops; `kill $(cat uw7.pid)` stops now.
Log: uw7.log; on failure the screenshot is kept as uw7_fail.png.
"""
import sys
import time

import cv2
import numpy as np

from android import macro
from triglav import actions, files, login, loop, loot
from android.device import pause, save_screenshot, screenshot, tap
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import hp, template

STOP = "uw7.stop"
ROUTE = "farms/uw7/route.ev"
EXIT = "farms/uw7/exit.ev"

# uw7 has 4 monsters of 9 XP and a boss of 50 XP (86 in all). Chests can be opened once the boss
# is dead: growth >= 50 cannot come from the small ones alone (36).
XP_BOSS = 50
XP_ALL = 86  # more than this is a misread (963 once read as 9263)
CLEAR_WAIT = 100  # s after the route until XP_BOSS is reached
CLEAR_CHECKS = 2  # reads in a row at or above the target (a misread must not end the fight)
INTERVAL = 0.5
# s after exit.ev before the next round (entering uw7): at 2 s the stats swipe was ignored
# (still loading), though the map looked ready
ENTER_WAIT = 4

# Templates from uw7_wall.png / uw7_chests4.png. Both are fixed in the room: the pile's
# top-left is always STAR_FROM_PILE away from the star's (measured on 6 screenshots).
# The star is matched at half resolution (STAR_SCALE): the full-size template (254 KB) made the
# deploy upload hang. Coordinates below are full-size screen coordinates.
STAR = "farms/uw7/templates/star.png"  # 280x135 (560x270 on screen), the whole star circle
STAR_SCALE = 2
STAR_HALVES = ((0, 150), (130, 280))  # x ranges of the template: found when half is off-screen
PILE = "farms/uw7/templates/pile.png"  # 240x170, gold pile + red mushroom at the back wall
STAR_FROM_PILE = (-236, 444)
MATCH_MIN = 0.6  # visible 0.69-1.0 (pile with the character on it ~0.7), not on screen ~0.25
# Bounding box of the star circle's outline in star template coordinates (x0, y0, x1, y1).
STAR_BOX = (13, 10, 545, 260)
# Start of each round: the screen must show the uw7 entrance (the corridor with the red mushroom
# above the character; the B1 floor label is the same on uw1-uw8). Cut from 720x1522 screenshot
# (100, 430)-(620, 574), stored at half resolution like the star. Measured: entrance 0.96-1.0 at
# (100, 430); back of the room, after stepping on the star, stats panel open <= 0.28.
ENTRANCE = "farms/uw7/templates/entrance.png"  # 260x72 (520x144 on screen)
ENTRANCE_AT = (100, 430)
ENTRANCE_MIN = 0.6
ENTRANCE_TOLERANCE = 20
ENTRANCE_WAIT = 10  # s: entering uw7 may still be loading after ENTER_WAIT
# A chest, and the straight walk to it, must stay out of STAR_BOX grown by MARGIN on every side.
# Keeping 20 px (later 40) from the star outline still let the character step on it.
MARGIN = 40
# Home (exit.ev starts there) is below the gold pile, not on it: walking onto the pile from the
# left gets stuck on the mushroom left of it. The tap goes to the pile's top-left + PILE_STAND +
# (0, HOME_DY); the character stops there with the pile's top-left at PILE_HOME (measured twice:
# (281-282, 627-628); on the pile itself it was (281, 741)).
PILE_STAND = (79, 99)
HOME_DY = 150
PILE_HOME = (281, 428)  # 720x1522 (627 at 720x1920)
TAP_AREA = (60, 150, 660, 1050)  # taps outside the screen (or on the HUD) do nothing
HOME_TOLERANCE = 40
HOME_WALKS = 8  # go_home taps at most this often (each to the edge of TAP_AREA at most)
# Dead reckoning when neither the pile nor the star is on screen (a chest far to the side took the
# character there): the camera offset since the last screenshot with a known pile (camera_far).
# phaseCorrelate wraps around (a 414 px walk left reads as 246 px right), so every wrap of its
# result is checked by how well the two screenshots match where they overlap: the right one
# 0.44-0.89, wrong ones <= 0.47 (and 1.0 on slivers of plain dark map, hence FAR_MIN_AREA).
FAR_MIN_AREA = 0.2  # of the map area: right ones on uw7_fail.png >= 24%, the 1.0 slivers <= 15%
FAR_MIN_SCORE = 0.35
ESTIMATE_MARGIN = 2 * MARGIN  # walks planned with an estimated star keep more distance
MAX_CHEST_FAILS = 3
# Before each move (a chest, a walk home): a changing HP means a small monster is attacking (or
# HP regenerating), so wait until it read the same for HP_STABLE s; after HP_WAIT s move anyway.
HP_STABLE = 3
HP_WAIT = 120
HP_INTERVAL = 0.5
# Before the route: wait (HP regenerates) until the HP is at least HP_FULL % (as gl1).
HP_FULL = 90
HP_FULL_WAIT = 100
# Below the gold pile, before leaving: wait for monsters again and open chests that came into view
# (monsters that died late or off-screen), up to SWEEPS times.
SWEEPS = 3
Failed = loot.Failed
InventoryFull = loot.InventoryFull

_seen = None  # (screenshot, pile top-left) of the last screenshot where the pile was known
# Where the character stood (relative to the pile's top-left) before each chest of this round:
# go_home walks back along them when the straight walk home would pass the star.
_trail = []


def match(img, tpl):
    r = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, xy = cv2.minMaxLoc(r)
    return xy, score


def _map_gray(img):
    x0, y0, x1, y1 = actions.SHIFT_ROI
    return cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)


def camera_far(a, b):
    """Like actions.camera_offset (a spot at (x, y) in a is at (x + dx, y + dy) in b), also for
    walks of more than half the screen; None if no wrap of the phaseCorrelate result fits."""
    ga, gb = _map_gray(a), _map_gray(b)
    (dx, dy), _ = cv2.phaseCorrelate(ga, gb)
    h, w = ga.shape
    best = None
    for kx in (-1, 0, 1):
        for ky in (-1, 0, 1):
            x, y = int(round(dx + kx * w)), int(round(dy + ky * h))
            if abs(x) >= w or abs(y) >= h or (w - abs(x)) * (h - abs(y)) < FAR_MIN_AREA * w * h:
                continue
            oa = ga[max(0, -y):h - max(0, y), max(0, -x):w - max(0, x)]
            ob = gb[max(0, y):h - max(0, -y), max(0, x):w - max(0, -x)]
            s = float(cv2.matchTemplate(oa, ob, cv2.TM_CCOEFF_NORMED)[0, 0])
            if best is None or s > best[0]:
                best = (s, x, y)
    if best is None or best[0] < FAR_MIN_SCORE:
        log(f"  camera offset not found ({best[0] if best else 0:.2f})")
        return None
    return best[1], best[2]


def locate(img):
    """(star top-left, pile top-left, found) on screen. Each is also derived from the other, so one
    visible is enough. If neither is (found False), both are estimated from the last screenshot
    with a known pile and how far the camera moved since (None if that fails too)."""
    global _seen
    star_tpl = template.load(STAR)
    small = cv2.resize(img, None, fx=1 / STAR_SCALE, fy=1 / STAR_SCALE, interpolation=cv2.INTER_AREA)
    best = None
    for x0, x1 in STAR_HALVES:
        (x, y), s = match(small, star_tpl[:, x0:x1])
        if s >= MATCH_MIN and (best is None or s > best[1]):
            best = (((x - x0) * STAR_SCALE, y * STAR_SCALE), s)
    (px, py), ps = match(img, template.load(PILE))
    pile = (px, py) if ps >= MATCH_MIN else None
    star = best[0] if best else None
    dx, dy = STAR_FROM_PILE
    if star is None and pile:
        star = (pile[0] + dx, pile[1] + dy)
    if pile is None and star:
        pile = (star[0] - dx, star[1] - dy)
    log(f"  star {star} ({best[1] if best else 0:.2f}), pile {pile} ({ps:.2f})")
    found = pile is not None
    if not found and _seen is not None:
        d = camera_far(_seen[0], img)
        if d is not None:
            pile = (_seen[1][0] + d[0], _seen[1][1] + d[1])
            star = (pile[0] + dx, pile[1] + dy)
            log(f"  estimated: camera moved {d} -> star {star}, pile {pile}")
    if pile is not None:
        _seen = (img, pile)
    return star, pile, found


def check_entrance():
    """Fail unless the screen shows the uw7 entrance (route.ev starts there) within ENTRANCE_WAIT s.
    On failure the game is paused first (screen kept as uw7_entrance.png): with the uw7 door
    closed, exit.ev leaves the character outside, where monsters would kill it."""
    tpl = template.load(ENTRANCE)
    deadline = time.time() + ENTRANCE_WAIT
    while True:
        img = screenshot()
        small = cv2.resize(img, None, fx=1 / STAR_SCALE, fy=1 / STAR_SCALE, interpolation=cv2.INTER_AREA)
        (x, y), s = match(small, tpl)
        x, y = x * STAR_SCALE, y * STAR_SCALE
        ok = s >= ENTRANCE_MIN and max(abs(x - ENTRANCE_AT[0]), abs(y - ENTRANCE_AT[1])) <= ENTRANCE_TOLERANCE
        if ok or time.time() > deadline:
            log(f"  entrance ({x}, {y}) ({s:.2f})")
            if not ok:
                save_screenshot("uw7_entrance.png", img)
                tap(*login.PAUSE, "pause (not at the uw7 entrance)")
                raise Failed(f"not at the uw7 entrance (match {s:.2f} at ({x}, {y}), want {ENTRANCE_AT})")
            return
        time.sleep(0.5)


def star_box(star, margin=MARGIN):
    """The no-go rectangle on screen: the star circle's bounding box grown by margin."""
    x0, y0, x1, y1 = STAR_BOX
    return (star[0] + x0 - margin, star[1] + y0 - margin, star[0] + x1 + margin, star[1] + y1 + margin)


def clear_of_star(star, x, y, margin=MARGIN):
    """True if (x, y) and the straight walk to it from the character stay out of star_box."""
    x0, y0, x1, y1 = star_box(star, margin)
    cx, cy = actions.CHAR
    for t in np.linspace(0, 1, 50):
        px, py = cx + t * (x - cx), cy + t * (y - cy)
        if x0 <= px <= x1 and y0 <= py <= y1:
            return False
    return True


def toward(x, y):
    """(x, y), or if it is outside TAP_AREA the point where the line from the character to it
    leaves TAP_AREA: the same direction, so the walk keeps clear of the star like the full one."""
    cx, cy = actions.CHAR
    x0, y0, x1, y1 = TAP_AREA
    t = 1.0
    for v, c, lo, hi in ((x, cx, x0, x1), (y, cy, y0, y1)):
        if v < lo:
            t = min(t, (lo - c) / (v - c))
        elif v > hi:
            t = min(t, (hi - c) / (v - c))
    return round(cx + t * (x - cx)), round(cy + t * (y - cy))


def wait_boss_dead(start):
    """The stats panel stays open (it updates live) until the XP has grown by XP_BOSS."""
    xp = actions.wait_xp(start + XP_BOSS, CLEAR_WAIT, CLEAR_CHECKS, INTERVAL, most=start + XP_ALL)
    if xp is None:
        raise Failed(f"XP after {CLEAR_WAIT} s still below {start + XP_BOSS}")
    log(f"  XP grew by {xp - start}")


def wait_hp_full():
    deadline = time.time() + HP_FULL_WAIT
    while True:
        pct = hp.hp(screenshot())
        log(f"  HP {pct}% (want >= {HP_FULL}%)")
        if pct >= HP_FULL:
            return
        if time.time() > deadline:
            raise Failed(f"HP not >= {HP_FULL}% after {HP_FULL_WAIT} s")
        time.sleep(1)


def wait_hp_stable(what):
    """Stay put until the HP has read the same for HP_STABLE s (at most HP_WAIT s)."""
    start = since = time.time()
    last = hp.hp(screenshot())
    changed = False
    while time.time() - since < HP_STABLE:
        if time.time() - start > HP_WAIT:
            log(f"  HP still changing after {HP_WAIT} s ({last}%): {what} anyway")
            return
        time.sleep(HP_INTERVAL)
        pct = hp.hp(screenshot())
        if pct != last:
            log(f"  HP {last}% -> {pct}%: wait ({what})")
            last, since, changed = pct, time.time(), True
    if changed:
        log(f"  HP stable at {last}% after {time.time() - start:.0f} s")


def open_chests(free):
    """Open the safe chests topmost first until none is left. The camera follows the character,
    so the chests and the star are found again before each chest. Returns (free inventory slots
    left, chests opened); raises InventoryFull once there are none."""
    opened = fails = 0
    while fails < MAX_CHEST_FAILS:
        wait_hp_stable("before a chest")
        img = screenshot()
        star, pile, found = locate(img)
        if not found:
            log("star circle not found: no chest is safe")
            break
        chests = template.find(img, actions.CHEST, max_matches=20, roi=actions.CHEST_ROI)
        safe = [c for c in chests if clear_of_star(star, c[0], c[1])]
        for c in chests:
            log(f"  chest ({c[0]}, {c[1]}) {c[2]}: {'safe' if c in safe else 'NEAR THE STAR, skipped'}")
        if not safe:
            break
        x, y, _ = min(safe, key=lambda c: c[1])
        _trail.append((actions.CHAR[0] - pile[0], actions.CHAR[1] - pile[1]))
        free, ok = loot.open_chest("uw7", x, y, free, "topmost safe chest")
        if not ok:
            fails += 1
            continue
        fails = 0
        opened += 1
        time.sleep(0.3)
    log(f"opened {opened} chest(s)")
    files.items_log(f"uw7 opened {opened} chest(s)")
    return free, opened


def walk(x, y, what):
    """Tap (x, y) and wait until the camera (= the character) stops, max ~6 s."""
    tap(x, y, what)
    last = None
    for _ in range(30):
        time.sleep(0.2)
        _, pile, _ = locate(screenshot())
        if pile is not None and last is not None and \
                max(abs(pile[0] - last[0]), abs(pile[1] - last[1])) <= 2:
            break
        last = pile


def at_home(pile, found):
    return found and max(abs(pile[0] - PILE_HOME[0]), abs(pile[1] - PILE_HOME[1])) <= HOME_TOLERANCE


def go_home():
    """Walk to below the gold pile by the back wall (exit.ev starts there). The pile may be
    (partly) off-screen, its place derived from the star or (both off-screen) estimated from how
    far the camera moved: then the tap goes the same way but stays in TAP_AREA, and the character
    gets there in more than one walk (the last one with the pile on screen). If the straight walk
    would pass the star, it walks back to the last place on _trail it can reach safely instead
    (that walk is the way it came to a chest, reversed); if there is none, it fails."""
    for _ in range(HOME_WALKS):
        wait_hp_stable("before walking home")
        star, pile, found = locate(screenshot())
        if pile is None:
            raise Failed("gold pile not found")
        if at_home(pile, found):
            return
        margin = MARGIN if found else ESTIMATE_MARGIN
        what = "below the gold pile" if found else "toward the gold pile (estimated)"
        x, y = toward(pile[0] + PILE_STAND[0], pile[1] + PILE_STAND[1] + HOME_DY)
        if not clear_of_star(star, x, y, margin):
            log(f"  walk to ({x}, {y}) ({what}) passes the star circle: walk back the way it came")
            x = None
            for i in reversed(range(len(_trail))):
                tx, ty = pile[0] + _trail[i][0], pile[1] + _trail[i][1]
                if max(abs(tx - actions.CHAR[0]), abs(ty - actions.CHAR[1])) <= HOME_TOLERANCE:
                    del _trail[i:]  # standing there already
                    continue
                x, y = toward(tx, ty)
                if clear_of_star(star, x, y, margin):
                    del _trail[i + 1:]  # kept until reached: the tap may stop short of it
                    what = f"back to where it stood before chest {i + 1}"
                    break
                x = None
            if x is None:
                raise Failed("no way back to the gold pile keeps clear of the star circle")
        walk(x, y, what)
    _, pile, found = locate(screenshot())
    if pile is None or not at_home(pile, found):
        raise Failed(f"not below the gold pile (pile at {pile}, want {PILE_HOME})")


def round_():
    global _seen
    _seen = None  # a new visit of uw7
    _trail.clear()
    free = loot.free_slots()
    if free <= 0:
        raise InventoryFull("inventory full before the round")
    step(0, f"check the uw7 entrance, HP >= {HP_FULL}%, read the XP")
    check_entrance()
    wait_hp_full()
    start = actions.read_xp()
    step(1, "route")
    macro.play(ROUTE)
    step(2, f"wait until the XP has grown by {XP_BOSS} (boss dead)")
    time.sleep(1)  # the character may still be moving right after the route
    wait_boss_dead(start)
    step(3, "open the chests")
    time.sleep(1)
    free, _ = open_chests(free)
    step(4, "walk to below the gold pile")
    go_home()
    for _ in range(SWEEPS):
        step(5, "check again for chests")
        free, opened = open_chests(free)
        if not opened:
            break
        go_home()
    else:
        log(f"still chests after {SWEEPS} checks: leave anyway")
    step(6, "check that Kills is 0")
    actions.check_no_kills()
    step(7, "leave and enter uw7")
    macro.play(EXIT)
    pause(ENTER_WAIT, "(entering uw7)")


def run(n):
    # Fail before walking in, not at the chests: a broken deploy leaves unreadable templates.
    for t in (STAR, PILE, ENTRANCE, actions.CHEST):
        try:
            template.load(t)
        except FileNotFoundError:
            raise Failed(f"cannot read {t} (broken deploy? run ./android/deploy.sh again)") from None
    loop.stop_requested(STOP)
    rounds = 0
    while not n or rounds < n:
        if loop.stop_requested(STOP):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        round_()
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main():
    set_file("uw7.log")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    loop.catch_signals()
    with loop.pidfile("uw7.pid"):
        try:
            run(n)
        except InventoryFull as e:
            set_step("-"); log(f"=== {e}")
            print(e)
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except (Failed, actions.PanelError) as e:
            set_step("-"); log(f"=== failed: {e}")
            safely(save_screenshot, "uw7_fail.png")
            return 1
        except Exception:
            log_exception()
            safely(save_screenshot, "uw7_fail.png")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
