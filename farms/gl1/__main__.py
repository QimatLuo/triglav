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
Outside, every chest is opened and its item read: wanted items are taken, others are taken
while more than one slot is free and discarded otherwise (the last slot is kept for a wanted
item; potions count as free). With no slot free, a potion is drunk before the next chest to
make room. A wanted item with the inventory full (and no potion)
stops the loop right there, outside with the item info open (exit 0, gl1_full.png).
`touch gl1.stop` finishes the current round (sells) and stops; `kill $(cat gl1.pid)` stops now.
Log: gl1.log; on failure the screenshot is kept as gl1_fail.png.
"""
import sys
import time

from triglav import actions, files, items, loop, potion, shop
from android.device import check, hold, save_screenshot, screenshot, tap
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import hp, item_info, loot_popup
from triglav.wanted import wanted

TAG = "gl1"
STOP = "gl1.stop"
# XP of all the monsters outside Gilbeez's house: once the XP has grown by this, they are dead.
XP_CLEAR = 56 * 3
CLEAR_WAIT = 100  # s after leaving the house until XP_CLEAR is reached; then: no monsters, go on
kills_ok = False  # --kills-ok


class Failed(Exception):
    pass


class InventoryFull(Exception):
    """A wanted item is in the chest but the inventory is full: stop with its info open."""


def wait_until(seconds, what, fn, interval=0.1):
    """Screenshot every interval s until fn(img) is truthy; returns that value, or None."""
    deadline = time.time() + seconds
    while True:
        r = fn(screenshot())
        if r or time.time() > deadline:
            log(f"  {what}: {r}")
            return r or None
        time.sleep(interval)


def read_item(img):
    """(name, color) on the item info overlay, ("", None) if it is open but the name is not
    readable yet, None if it is not open."""
    if not item_info.overlay_open(img):
        return None
    n = item_info.name(img)
    return (n, item_info.name_color(img)) if n else ("", None)


def loot_item():
    """Tap the loot popup and read the item info overlay as soon as it is up. Returns
    (name, color, description); name is None for gold (no overlay, the popup is gone) and "" if
    the overlay is open but the name cannot be read."""
    tap(*actions.LOOT, "loot")
    item = wait_until(1.5, "item info (name, color)", read_item)
    if item is None:
        img = screenshot()
        log("  take ring %.2f, loot ring %d-%d" % item_info.rings(img))
        if loot_popup.visible(img):
            raise Failed("item info did not open")
        return None, None, ""
    if not item[0]:
        # The overlay may still be fading in: read again for a moment.
        item = wait_until(1, "item name", lambda img: (r := read_item(img)) and r[0] and r) or item
    desc = item_info.description(screenshot())
    log(f"  description: {desc!r}")
    return (*item, desc)


def take_or_discard(name, color, desc, free, spare=0):
    """Decide on the item whose info is open. spare: potions that can still be drunk for room,
    counted as free when deciding whether a non-wanted item may take the last real slot.
    Returns the free inventory slots left."""
    keeper = not name or wanted(name, desc)  # unreadable: treat it as wanted, never discard it
    label = items.label(color, name)
    if free == 0 and keeper:
        files.items_log(f"gl1 full, left {label}")
        raise InventoryFull(f"inventory full, wanted item left in the chest: {label}")
    if not keeper and (free <= 0 or free + spare <= 1):
        # The last free slot is kept for a wanted item.
        tap(*actions.DISCARD, f"discard {label}")
        action = "discard"
    else:
        tap(*actions.TAKE, f"take {label}")
        action, free = "take", free - 1
    if not wait_until(2, "item info closed", lambda img: not item_info.overlay_open(img)):
        # Undiscardable items (keys) ignore the trash button.
        files.items_log(f"gl1 left {label}")
        raise Failed(f"item info still open after {action} {label}")
    files.items_log(f"gl1 {action} {label}")
    return free


def open_chests(free):
    """7: open the chests nearest-first until none is left. Each item is read: wanted items
    are taken (stop if the inventory is full), others are taken while more than one slot is
    free (sold at the next visit to the shop) and discarded otherwise, the last slot is kept for
    a wanted item; gold needs no room. Potions count as spare slots: with no slot free, one is
    drunk before the next chest to free its slot. Opened chests disappear here."""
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
        spare = potion.count(img)
        if spare:
            log(f"  +{spare} potion(s) (can be drunk for room)")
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
        name, color, desc = loot_item()
        if name is None:
            files.items_log("gl1 gold")
            continue
        free = take_or_discard(name, color, desc, free, spare)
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

    step(6, f"wait until the XP has grown by {XP_CLEAR} (monsters dead)")
    time.sleep(1)  # the character may still be moving right after the hold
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
        except InventoryFull as e:
            set_step("-"); log(f"=== {e}")
            safely(save_screenshot, "gl1_full.png")
            return 0
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except (Failed, shop.Failed, actions.PanelError) as e:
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
