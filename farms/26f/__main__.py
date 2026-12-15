"""26f farm loop: lure the monsters on 26F, let them die (DR reflection), open the chests they drop
and keep wanted items (the shared list in triglav/wanted.py). See AGENTS.md in this directory.
Start (and end) state: on 25F where the stairs from 26F arrive.

    sh android/bin/tg 26f [N] [--slot S]   at most N rounds (default: until the inventory is full),
                                           logging in with save slot S (default 1)

Needs wm size 720x1522 (the layout shared with the iPhone).

Each round: play route.ev (take the stairs to 26F and walk ahead to lure the monsters), wait until
the map is still (no monster moving), then repeatedly open the chest nearest the character and
wait until the map is still again, until no chest is left. Then check on the stats panel that
Kills is still 0 and play exit.ev (take the stairs back to 25F); if Kills is not 0, quit and log
in again instead (triglav/login.py: back on 25F) and walk to the right door, then go on.
While waiting for the map to be still, HP below HP_MIN % drinks a potion (Potion or Greater
Potion picked up from the chests) at once; without one the same relogin happens.
Prints "found <name>: <description>" per item taken. With the inventory full and a chest left,
a potion is drunk to free a slot; without one the chests
left are not opened and the round ends as usual (Kills check, exit.ev or relogin); back on 25F
with a Gift Box in the inventory, go down to 10F (log in again: the middle of the floor, tap the
teleporter on the left: 5 floors down; 25F -> 20F -> 15F -> 10F), give the Gift Boxes to the NPC
there one at a time (each drops a chest: its item is taken or discarded as usual; then teleport
to 15F, log in again, teleport back to 10F), then go back up (10F -> 15F, log in again and take
the teleporter on the right: 15F -> 20F -> 25F, log in again and walk to the right door) and go
on farming. Bananas, Crunchy Skeleton Cookies and Roast Legs with Bone (BANANAS: the same kind of
item; with or without Gift Boxes) are swapped the same way with the monkey NPC on 25F (walking
next to it swaps one for a chest; then back in front of the stairs and into
26F so the game saves, and log in again). Without Gift Box nor Banana a potion is drunk (one
slot free) and the farming goes on; without a potion either, just stop.
The swaps do not wait for a full inventory: a round starting (on 25F) with only one slot free
(potions count as free: drinking one frees its slot)
swaps the Gift Boxes and Bananas in the inventory first.
`touch 26f.stop` finishes the current round and stops; `kill $(cat 26f.pid)` stops now.
Log: 26f.log; on failure the screenshot is kept as 26f_fail.png.
"""
import os
import sys
import time

from android import macro
from triglav import actions, files, login, loop, loot, potion
from android.device import pause, save_screenshot, screenshot, tap
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import floor, inventory, item_info, template
from triglav.wanted import words

TAG = "26f"
STOP = "26f.stop"
ROUTE = "farms/26f/route.ev"
EXIT = "farms/26f/exit.ev"
GIFT_BOX = "farms/26f/templates/gift_box.png"  # guide/img/x00_240.png
BANANA = "farms/26f/templates/banana.png"  # guide/img/x01_122.png
# Items of the Banana kind: the monkey NPC swaps any of them for a chest.
BANANAS = {
    "Banana": BANANA,
    "Crunchy Skeleton Cookie": "farms/26f/templates/skeleton_cookie.png",  # guide/img/x00_105.png
    "Roast Leg with Bone": "farms/26f/templates/roast_leg.png",  # guide/img/x00_254.png
}
# Given to the NPCs: never locked (a locked item may not be taken) nor deleted for room.
TRADE = [words(n).strip() for n in ("Gift Box", *BANANAS)]


def trade_item(name):
    return any(t in words(name) for t in TRADE)

# s until the map is still: monsters walk slowly from the bottom of the screen (on the first
# test they were still coming 2.5 min after the route)
STILL_WAIT = 100
# s after exit.ev before the next round (arriving on 25F)
ENTER_WAIT = 4
# Map coordinates below are input coordinates at wm size 720x1522: the 720x1920 ones minus 199
# (the map is centered, see triglav/actions.py).
# After logging in (save slot SLOT, on 25F) the character stands left of where exit.ev
# ends: walk in front of the right door. A steeper tap (470, 571) got the character stuck.
FLOOR = 25
FLOOR_WAIT = 15  # s after logging in until the floor is read on screen
SLOT = 1  # save slot (triglav.login.SLOTS), --slot
DOOR = (530, 591)
DOOR_WAIT = 3
# While waiting for the map to be still: HP below HP_MIN % -> drink a potion at once (not again
# for POTION_COOLDOWN s: the HP takes a moment to come up); without a potion, HP_LOW_READS reads
# in a row (1 s apart) -> log in again and start over.
HP_MIN = 50
HP_LOW_READS = 1  # the HP drops fast: a second read 1 s later was already lower
POTION_COOLDOWN = 2
# Inventory full with a Gift Box: on these floors logging in again puts the character in the
# middle, where the teleporter on the left (TELEPORTER, about 2 s with the floor change) goes
# 5 floors down.
DOWN_FROM = (25, 20, 15)
TELEPORTER = (75, 681)  # right part of the ring: x < 60 is the stats panel handle
TELEPORT_WAIT = 8
SAVE_WAIT = 2  # s on a new floor until the game has saved there
# On 10F, arriving from 15F's left teleporter (all hard-coded, the screen is the same each time):
# tapping the gift NPC walks there and swaps one Gift Box for a chest dropped at GIFT_CHEST;
# after opening it the 15F teleporter is at TO_15F.
GIFT_NPC = (265, 564)  # next to the NPC (tapped by the user on 2026-12-26)
GIFT_CHEST = (268, 676)
GIFT_WAIT = 8  # s after tapping an NPC until the item it takes is gone from the inventory
GIFT_CHEST_WAIT = 3  # s after the Gift Box is gone until its chest opens (1.2 s was too early)
TO_15F = (615, 831)
# Going back up: after logging in on 15F/20F the teleporter on the right goes 5 floors up.
UP_FROM = (15, 20)
TELEPORTER_UP = (655, 681)  # centre about (665, 681)
# On 25F at the start (right door): the monkey NPC is at the right edge (680, 571), tapping it
# does nothing; walking to BANANA_NPC (next to it) swaps one of BANANAS for a chest at BANANA_CHEST.
BANANA_NPC = (600, 601)
BANANA_CHEST = (385, 679)
# After a Banana chest: tap in front of the stairs (the start; the walk ends ~37 px above it) and
# play route.ev's first touch (the stairs) to reach 26F: the game only saves the item on a floor
# change. Taps on the door itself (85, 631) or paths past the pillar got stuck.
STAIRS_FRONT = (98, 715)
STAIRS_WAIT = 6  # s after route.ev's first touch until 26F is read


class Failed(Exception):
    pass


def wait_floor(n, seconds):
    deadline = time.time() + seconds
    while (f := floor.floor(screenshot())) != n:
        if time.time() > deadline:
            raise Failed(f"floor {n} not read (floor {f})")
        time.sleep(0.3)


def log_in(n):
    """Log in again (triglav.login, save slot SLOT: back where the game last saved, floor n)."""
    login.relogin(tap, SLOT)
    wait_floor(n, FLOOR_WAIT)


def relogin():
    """Log in again (back on 25F), walk in front of the right door (where exit.ev ends)."""
    log_in(FLOOR)
    tap(*DOOR, "in front of the right door"); pause(DOOR_WAIT)


def down_to_10f():
    """From 25F: log in again (middle of the floor), take the teleporter on the left, 3 times."""
    for n in DOWN_FROM:
        step(5, f"{n}F -> {n - 5}F")
        log_in(n)
        tap(*TELEPORTER, "teleporter on the left")
        wait_floor(n - 5, TELEPORT_WAIT)
        pause(SAVE_WAIT, f"(saving on {n - 5}F)")


def count(icon, img=None):
    return len(inventory.icon_slots(screenshot() if img is None else img,
                                    inventory.load_icon(icon)))


def gift_boxes(img=None):
    return count(GIFT_BOX, img)


def bananas(img=None):
    """How many BANANAS items the inventory holds."""
    img = screenshot() if img is None else img
    return sum(count(icon, img) for icon in BANANAS.values())


def swap(n, counter, what, npc, chest, chest_wait=1.2):
    """Tap npc (the character walks there and swaps one item), wait until counter() (how many
    such items the inventory holds) drops below n, wait chest_wait s, open the chest it drops at
    chest. Returns how many are left."""
    tap(*npc, f"{what} NPC")
    deadline = time.time() + GIFT_WAIT
    while (left := counter()) >= n:
        if time.time() > deadline:
            raise Failed(f"{what} not taken by the NPC ({left} left)")
        time.sleep(0.5)
    files.items_log(f"{TAG} gave a {what} ({left} left)")
    pause(chest_wait, "(chest dropping)")
    try:
        _, ok = loot.open_chest(TAG, *chest, loot.free_slots(), f"{what} chest",
                                protect=trade_item)
    except loot.InventoryFull as e:
        # Expected: the inventory was full before the swap, the item took the freed slot.
        log(f"  {e}")
        if item_info.overlay_open(screenshot()):
            tap(*actions.EMPTY, "close the item info (left in the chest)"); pause(1)
        ok = True
    if not ok:
        raise Failed(f"no loot from the {what} chest")
    return left


def stairs_to_26f():
    """From next to the Banana NPC's chest: in front of the stairs, take them to 26F."""
    tap(*STAIRS_FRONT, "in front of the stairs"); pause(3)
    macro.play(ROUTE, "stairs to 26F", last=1)
    wait_floor(26, STAIRS_WAIT)


def swap_bananas(n):
    """On 25F at the start: swap the BANANAS items one at a time with the monkey NPC; after each, take
    the stairs to 26F (the game saves the item only on a floor change) and log in again (back at
    the start). Returns how many were given."""
    given = 0
    while n:
        step(9, f"give a Banana ({n} left)")
        left = swap(n, bananas, "Banana", BANANA_NPC, BANANA_CHEST)
        given += n - left
        n = left
        step(9, "stairs to 26F (save), relogin (back to the start)")
        stairs_to_26f()
        relogin()
    return given


def swap_gifts(n):
    """On 10F (arrived from 15F): give a Gift Box to the NPC, open the chest it drops; back to 15F,
    log in again and come back to 10F, until no Gift Box is left. Returns how many were given."""
    given = 0
    while n:
        step(6, f"give a Gift Box ({n} left)")
        left = swap(n, gift_boxes, "Gift Box", GIFT_NPC, GIFT_CHEST, GIFT_CHEST_WAIT)
        given += n - left
        n = left
        if not n:
            break
        step(7, "10F -> 15F -> 10F")
        tap(*TO_15F, "teleporter to 15F")
        wait_floor(15, TELEPORT_WAIT)
        pause(SAVE_WAIT, "(saving on 15F)")
        log_in(15)
        tap(*TELEPORTER, "teleporter on the left")
        wait_floor(10, TELEPORT_WAIT)
        pause(SAVE_WAIT, "(saving on 10F)")
    return given


def up_to_25f():
    """From 10F (after the last gift chest): 15F, then log in again and take the teleporter on the
    right twice; on 25F log in again and walk to the right door (where a round starts)."""
    step(8, "10F -> 15F")
    tap(*TO_15F, "teleporter to 15F")
    wait_floor(15, TELEPORT_WAIT)
    pause(SAVE_WAIT, "(saving on 15F)")
    for n in UP_FROM:
        step(8, f"{n}F -> {n + 5}F")
        log_in(n)
        tap(*TELEPORTER_UP, "teleporter on the right")
        wait_floor(n + 5, TELEPORT_WAIT)
        pause(SAVE_WAIT, f"(saving on {n + 5}F)")
    step(8, "relogin on 25F")
    relogin()


def inventory_full(e):
    """On 25F with a full inventory: swap the Gift Boxes on 10F (and come back), then the BANANAS
    items here; with neither, drink a potion (frees its slot). Returns None (go on farming), or the
    message to stop with if none of these worked."""
    img = screenshot()
    gifts, n_bananas, potions = gift_boxes(img), bananas(img), potion.count(img)
    what = f"{gifts} Gift Box(es), {n_bananas} Banana(s), {potions} potion(s)"
    log(f"{e}: {what}")
    files.items_log(f"{TAG} {e}: {what}")
    if not gifts and not n_bananas:
        if not potions:
            return f"{e}, no Gift Box, Banana nor potion"
        if not potion.drink_for_room(TAG, img):
            return f"{e}, no Gift Box nor Banana, the potion was not drunk"
        return None
    swap_all(gifts, n_bananas)
    return None


def swap_all(gifts, n_bananas):
    """On 25F at the start: swap the Gift Boxes on 10F (and come back), then the BANANAS items."""
    if gifts:
        down_to_10f()
        given = swap_gifts(gifts)
        log(f"gave {given} Gift Box(es) on 10F")
        up_to_25f()
        files.items_log(f"{TAG} gave {given} Gift Box(es), back on 25F")
        # a gift chest may have held a Banana
        n_bananas = bananas()
    if n_bananas:
        given = swap_bananas(n_bananas)
        log(f"gave {given} Banana(s)")
        files.items_log(f"{TAG} gave {given} Banana(s)")


def room(img=None):
    """Free slots plus the potions (drinking one frees its slot at any time)."""
    img = screenshot() if img is None else img
    free, potions = loot.free_slots(img), potion.count(img)
    if potions:
        log(f"  +{potions} potion(s) (can be drunk for room)")
    return free, free + potions


def round_():
    img = screenshot()
    free, n = room(img)
    if n <= 0:
        raise loot.InventoryFull("inventory full before the round")
    # Almost full (one slot left, potions count as free): swap now rather than wait for a full
    # inventory.
    gifts, n_bananas = (gift_boxes(img), bananas(img)) if n <= 1 else (0, 0)
    if gifts or n_bananas:
        log(f"{n} free slot(s) (with potions), {gifts} Gift Box(es), {n_bananas} Banana(s): swap them")
        files.items_log(f"{TAG} {n} free slot(s) (with potions): {gifts} Gift Box(es), "
                        f"{n_bananas} Banana(s)")
        swap_all(gifts, n_bananas)
        free, n = room()
        if n <= 0:
            raise loot.InventoryFull("inventory full after the swaps")
    step(1, "route (25F -> 26F, lure the monsters)")
    macro.play(ROUTE)
    step(2, "open the chests")
    full = None
    try:
        free = loot.open_chests(TAG, free, STILL_WAIT,
                                potion.Watch(TAG, HP_MIN, HP_LOW_READS, cooldown=POTION_COOLDOWN),
                                make_room=potion.MakeRoom(TAG), spare=potion.count,
                                protect=trade_item)
    except loot.InventoryFull as e:
        log(f"{e}: leave the chests left")
        if item_info.overlay_open(screenshot()):
            tap(*actions.EMPTY, "close the item info (left in the chest)"); pause(1)
        full = e
    except loot.LowHp as e:
        log(f"{e}, below {HP_MIN}%: log in again")
        safely(save_screenshot, "26f_hp.png")
        files.items_log(f"{TAG} {e}: relogin")
        step(4, "relogin (back to 25F)")
        relogin()
        return
    step(3, "check that Kills is 0")
    kills = actions.read_kills()
    if kills != 0:
        log(f"Kills is {kills}, not 0: log in again")
        safely(save_screenshot, "26f_kills.png")
        files.items_log(f"{TAG} Kills {kills}: relogin")
        actions.close_stats()
        step(4, "relogin (back to 25F)")
        relogin()
        return
    actions.close_stats()
    step(4, "back to 25F")
    macro.play(EXIT)
    pause(ENTER_WAIT, "(arriving on 25F)")
    if full:
        raise full


def run(n):
    for f in (ROUTE, EXIT, GIFT_BOX, *BANANAS.values(), potion.POTION, potion.GREATER):
        if not os.path.exists(f):
            raise Failed(f"{f} missing (see farms/26f/AGENTS.md)")
    try:
        template.load(actions.CHEST)
    except FileNotFoundError:
        raise Failed(f"cannot read {actions.CHEST} (broken deploy? run ./android/deploy.sh again)") from None
    loop.stop_requested(STOP)
    rounds = 0
    while not n or rounds < n:
        if loop.stop_requested(STOP):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        try:
            round_()
        except loot.InventoryFull as e:
            set_step("-")
            msg = inventory_full(e)
            if msg:
                set_step("-"); log(f"=== {msg}")
                print(msg)
                return
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main():
    global SLOT
    set_file("26f.log")
    a = sys.argv[1:]
    if "--slot" in a:
        i = a.index("--slot")
        SLOT = int(a[i + 1])
        del a[i:i + 2]
    if SLOT not in login.SLOTS:
        print(f"no save slot {SLOT} (slots: {sorted(login.SLOTS)})")
        return 2
    n = int(a[0]) if a else 0
    loop.catch_signals()
    with loop.pidfile("26f.pid"):
        try:
            run(n)
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except (Failed, loot.Failed, actions.PanelError) as e:
            set_step("-"); log(f"=== failed: {e}")
            safely(save_screenshot, "26f_fail.png")
            return 1
        except Exception:
            log_exception()
            safely(save_screenshot, "26f_fail.png")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
