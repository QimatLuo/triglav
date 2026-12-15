"""gl1 farm loop. Start (and end) state: Gilbeez's shop is open. See AGENTS.md in this directory.

    sh android/bin/tg gl1 [N] [--kills-ok] [--xp XP]      N chest rounds (default: forever)

--kills-ok: Kills is still read on the stats panel after the chests but may be non-zero.
--xp XP: XP gain that means every monster is dead (default XP_CLEAR, the 3 blue ones; a strong
character also kills Char the Red Comet: 168 + 200 = 368).

Each round: sell every unlocked item (wanted items, triglav/wanted.py, are locked instead),
close the shop, wait for HP, read the XP on the stats panel, walk out of the house, wait there
with the stats panel open until the XP has grown by XP_CLEAR (all monsters dead; after
CLEAR_WAIT s without that, go on anyway: no more monsters are coming), open the
chests, check on the stats panel that Kills is still 0 (else stop, gl1_fail.png), walk back in,
open the shop again. The loop
stops right after selling, with the shop still open. Prints "sold N" per visit to the shop.
Outside, every chest is opened and its item read: wanted items are taken and locked at once (no
slot free: an unlocked non-wanted item is deleted for it, triglav/slots.py), others are taken
while a slot is free and discarded otherwise (no slot is kept free any more). With no slot free,
a potion is drunk before the next chest to make room. A wanted item with the inventory full and
nothing to delete stops the loop right there, outside with the item info open (exit 0).
`touch gl1.stop` finishes the current round (sells) and stops; `kill $(cat gl1.pid)` stops now.
Log: gl1.log; on failure the screenshot is kept as gl1_fail.png.
"""
import sys
import time

from triglav import actions, files, loop, loot, potion, shop, slots
from android.device import check, hold, save_screenshot, screenshot, tap
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import floor, hp, loot_popup

TAG = "gl1"
STOP = "gl1.stop"
# XP of all the monsters outside Gilbeez's house: once the XP has grown by this, they are dead.
XP_CLEAR = 56 * 3
CLEAR_WAIT = 100  # s after leaving the house until XP_CLEAR is reached; then: no monsters, go on
# Leaving and entering the house both go through a loading screen (no HUD) of ~4 s (2026-12-28).
# Inside, the screen below the room is black on both sides; outside it is not. Boxes (x0, y0, x1,
# y1); dark: every channel < DARK_V, black from DARK_SHARE of the box (inside 1.0, outside <= 0.2).
INSIDE_DARK = ((40, 700, 200, 1000), (520, 700, 700, 1000))
DARK_V = 30
DARK_SHARE = 0.9
FLOOR = 1  # HUD floor number here: unreadable on the loading screen
SCENE_WAIT = 15  # s after the hold until the new scene is recognised
kills_ok = False  # --kills-ok


class Failed(Exception):
    pass


def wait_until(seconds, what, fn, interval=0.1):
    """Screenshot every interval s until fn(img) is truthy; returns that value, or None."""
    deadline = time.time() + seconds
    while True:
        r = fn(screenshot())
        if r or time.time() > deadline:
            log(f"  {what}: {r}")
            return r or None
        time.sleep(interval)


def scene(img):
    """'inside' (the house), 'outside' or None (loading screen, fade)."""
    if floor.floor(img) != FLOOR:
        return None
    inside = all((img[y0:y1, x0:x1].max(axis=2) < DARK_V).mean() >= DARK_SHARE
                 for x0, y0, x1, y1 in INSIDE_DARK)
    return "inside" if inside else "outside"


def wait_scene(want):
    """Wait until the scene is want on two screenshots in a row (else Failed)."""
    deadline = time.time() + SCENE_WAIT
    last = None
    while True:
        s = scene(screenshot())
        if s == want and last == want:
            log(f"  {want}")
            return
        if time.time() > deadline:
            raise Failed(f"not {want} {SCENE_WAIT} s after the hold (scene: {s})")
        last = s
        time.sleep(0.2)


def open_chests(free):
    """7: open the chests nearest-first until none is left, each item: loot.handle_item (wanted:
    taken and locked, deleting an unlocked item for it if needed; others: taken while a slot is
    free, sold at the next visit); gold needs no room. With no slot free, a potion is drunk before the next chest to free its slot.
    Opened chests disappear here."""
    n = misses = 0
    while True:
        img = screenshot()
        c = actions.nearest_chest(img)
        log(f"  nearest chest: {c}")
        if not c:
            log("no more chests")
            break
        if free <= 0 and potion.drink_for_room(TAG, img):
            free = 1
            img = screenshot()
        tap(c[0], c[1], f"chest (score {c[2]})")
        if not wait_until(5, "loot popup", loot_popup.visible):
            misses += 1
            log(f"no loot after tapping the chest ({misses}/3)")
            if misses >= 3:
                log("give up on the chests")
                break
            continue
        misses = 0
        n += 1
        free = loot.handle_item(TAG, free, keep_others=True)
        log(f"{free} free inventory slot(s)")
    files.items_log(f"gl1 opened {n} chest(s)")
    return n


def round_(sold, free):
    step(2, "close the shop")
    actions.leave_shop(sold)

    step(3, "wait for full HP")
    # HP regenerates while waiting. 90% is enough: it is full by the time the screenshot has
    # been analysed.
    deadline = time.time() + 100
    while check("hp >= 90%", hp.hp) < 90:
        if time.time() > deadline:
            raise Failed("HP not full after 100 s")
        time.sleep(1)

    step(4, "read the XP")
    start = actions.read_xp()

    step(5, "leave the house")
    # Same direction as (160, 1350) at 720x1920, pulled in so it stays above the heart button.
    hold(200, 1049, 4000, "exit corridor (from Gilbeez)")

    wait_scene("outside")

    step(6, f"wait until the XP has grown by {XP_CLEAR} (monsters dead)")
    xp = actions.wait_xp(start + XP_CLEAR, CLEAR_WAIT, most=start + XP_CLEAR)
    if xp is None:
        # No monster for too long: open the chests that are there anyway.
        actions.close_stats()
        log(f"  XP after {CLEAR_WAIT} s still below {start + XP_CLEAR}: open the chests anyway")
    else:
        log(f"  XP grew by {xp - start}")

    step(7, f"open chests ({free} free inventory slot(s))")
    open_chests(free)

    if kills_ok:
        step(8, "read Kills (--kills-ok: may be non-zero)")
        actions.read_kills()
        actions.close_stats()
    else:
        step(8, "check that Kills is 0")
        actions.check_no_kills()

    step(9, "walk back into the house")
    hold(210, 465, 1000, "up-left, through the door")
    wait_scene("inside")

    step(10, "open the shop")
    hold(600, 251, 3000, "Gilbeez")


def run(n):
    loop.stop_requested(STOP)
    rounds = 0
    while True:
        sold, free = shop.sell(TAG, keep=potion.slots)  # a locked potion cannot be drunk
        if n and rounds >= n:
            break
        if loop.stop_requested(STOP):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        round_(sold, free)
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main():
    set_file("gl1.log")
    global kills_ok, XP_CLEAR
    a = sys.argv[1:]
    if "--xp" in a:
        i = a.index("--xp")
        XP_CLEAR = int(a[i + 1])
        del a[i:i + 2]
    if "--kills-ok" in a:
        a.remove("--kills-ok")
        kills_ok = True
    n = int(a[0]) if a else 0
    loop.catch_signals()
    with loop.pidfile("gl1.pid"):
        try:
            run(n)
        except loot.InventoryFull as e:
            set_step("-"); log(f"=== {e}")
            safely(save_screenshot, "gl1_full.png")
            return 0
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except (Failed, shop.Failed, loot.Failed, slots.Failed, actions.PanelError) as e:
            log(str(e))
            safely(save_screenshot, "gl1_fail.png")
            return 1
        except Exception:
            log_exception()
            safely(save_screenshot, "gl1_fail.png")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
