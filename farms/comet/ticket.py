"""Swap Disk #7 for the Lunatic Ticket when it drops with the inventory full, then lock the ticket and
Disk #8 (kept for gl1's Push Button). See AGENTS.md in this directory ("Lunatic Ticket").

Starts with the ticket's item info open (loot.InventoryFull) or its loot popup showing:
long-press Disk #7 (its slot detail replaces the item info) -> trash -> tap the loot popup again
(it stays after the detail closes) -> take -> long-press the new item -> lock -> long-press Disk #8
-> lock. Every tap on the detail (lock, trash, close) is only made once the detail is seen open
with the expected name: on the map the lock and close taps walk the character, and the trash can
is next to the lightning button.

    sh android/bin/tg farms.comet.ticket [--find]   the swap from the current screen;
                    --find: only print the disc and Push Button slots (no taps)
"""
import re
import sys
import time

from android.device import hold, save_screenshot, screenshot, tap
from triglav import actions, files, items, slots
from triglav.log import log, set_file
from triglav.slots import same
from triglav.vision import inventory, item_info, loot_popup
from triglav.wanted import words

TAG = "comet"
TICKET = "LUNATIC TICKET"
DISKS = {n: f"farms/comet/templates/disk{n}.png" for n in (7, 8, 9)}  # guide/img/x29_10N.png
# The other half of what Skull Wheels needs; with one in the inventory gl1 is not needed.
# 2027-01-02: its slot 0.77 / colour 1, every other slot <= 0.16.
PUSH_BUTTON = "farms/comet/templates/push_button.png"  # guide/img/x01_186.png
WAIT = 2  # s for the loot popup / item info to show up or go away
Failed = slots.Failed
SLOTS = slots.Slots(hold, tap, screenshot, save_screenshot, TAG)


def is_ticket(name):
    return TICKET in words(name or "")


def disk(n):
    return lambda name: re.search(rf"DISK\W*{n}\b", name.upper())


def push_buttons(img):
    """Inventory slots holding a Push Button (the inventory must not be dimmed)."""
    found = inventory.icon_slots(img, inventory.load_icon(PUSH_BUTTON), inventory.ROWS_1522)
    log(f"  Push Button: {found or 'none'}")
    return found


def disks(img):
    """{N: (x, y)} of Disk #7/#8/#9 in the inventory. The disc icons differ only in the digit: a
    slot goes to its best-matching icon (2027-01-02: the right one 0.75-0.78 / colour 1-2, the
    others 0.48-0.60 / 9-28; icon_slots' thresholds alone let #8 match #9's slot)."""
    scores = {n: {(x, y): (s, d) for x, y, s, d in
                  inventory.icon_scores(img, inventory.load_icon(p), inventory.ROWS_1522)}
              for n, p in DISKS.items()}
    found = {}
    for slot in scores[7]:
        n = max(scores, key=lambda k: scores[k][slot][0])
        s, d = scores[n][slot]
        if s >= inventory.ICON_SHAPE and d <= inventory.ICON_CENTRE:
            if n in found:
                log(f"  Disk #{n} in {found[n]} and {slot}: the first one")
            else:
                found[n] = slot
    log(f"  discs: {', '.join(f'#{n} at {xy}' for n, xy in sorted(found.items())) or 'none'}")
    return found


def wait_for(what, fn, seconds=WAIT):
    deadline = time.time() + seconds
    while True:
        img = screenshot()
        r = fn(img)
        if r or time.time() > deadline:
            log(f"  {what}: {r}")
            return r, img
        time.sleep(0.1)


def take_loot(name, accept):
    """Open the loot popup's item again (same name) and take it. Returns the slot it went to."""
    before = set(inventory.occupied_slots(screenshot()))
    if not item_info.overlay_open(screenshot()):
        up, img = wait_for("loot popup", loot_popup.visible)
        if not up:
            save_screenshot("comet_ticket_fail.png", img)
            raise Failed("no loot popup: the item is gone")
        tap(*actions.LOOT, "loot")
    opened, img = wait_for("item info", item_info.overlay_open)
    if not opened:
        save_screenshot("comet_ticket_fail.png", img)
        raise Failed("item info did not open")
    got = item_info.name(img)
    label = items.label(item_info.name_color(img), got)
    if not (same(got, name) or accept(got)):
        raise Failed(f"the loot is {got!r}, not {name!r}")
    tap(*actions.TAKE, f"take {label}")
    closed, img = wait_for("taken", lambda i: not item_info.overlay_open(i)
                           and len(set(inventory.occupied_slots(i)) - before) == 1)
    if not closed:
        save_screenshot("comet_ticket_fail.png", img)
        raise Failed(f"{got} not taken")
    files.items_log(f"{TAG} take {label}")
    (slot,) = set(inventory.occupied_slots(img)) - before
    log(f"  {label} in slot {slot}")
    return got, slot


def swap(name, accept=is_ticket):
    """The ticket (name, as read on its item info; accept(name): it counts as the ticket) is in
    the open chest, the inventory is full: delete Disk #7, take the ticket, lock it and Disk #8."""
    log(f"=== ticket {name!r}: Disk #7 out, the ticket in, lock it and Disk #8")
    found = disks(screenshot())
    if 7 not in found or 8 not in found:
        raise Failed(f"Disk #7 and #8 needed, found {sorted(found)}")
    SLOTS.delete(found[7], disk(7), unlock=True)
    got, slot = take_loot(name, accept)
    SLOTS.lock(slot, lambda n: same(n, got) or accept(n))
    SLOTS.lock(found[8], disk(8))
    files.items_log(f"{TAG} ticket swap done: {got}")
    log(f"=== {got} taken and locked, Disk #8 locked")
    return got


def main():
    set_file("comet.log")
    if "--find" in sys.argv[1:]:
        img = screenshot()
        print(disks(img), "Push Button:", push_buttons(img))
        return 0
    img = screenshot()
    if not item_info.overlay_open(img):
        if not loot_popup.visible(img):
            print("no item info / loot popup on screen", file=sys.stderr)
            return 1
        tap(*actions.LOOT, "loot")
        _, img = wait_for("item info", item_info.overlay_open)
    name = item_info.name(img)
    if not name:
        print("item name not read", file=sys.stderr)
        return 1
    # By hand: whatever is in the chest stands in for the ticket.
    swap(name, accept=lambda n: True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
