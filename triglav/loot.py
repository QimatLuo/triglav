"""Opening chests and dealing with their items, shared by the farms that keep wanted items
(uw7, 26f, gl4, gl1, comet): the shared list in triglav/wanted.py decides, wanted items (or
unreadable names: it may be the one) are taken and locked at once (triglav/slots.py); with no slot
free, an unlocked item that is not wanted (nor a potion, nor the farm's own protect items) is
deleted to make room. Anything else is discarded, or with keep_others (gl1, gl4: sold at the next
visit to the shop) taken while a slot is free: no slot is kept free for a wanted item any more.
Items that cannot be discarded (keys) are left in the chest. `tag` (the farm) prefixes items.log lines and the screenshots
<tag>_found.png / <tag>_full.png.
"""
import math
import time

from . import actions, files, items, login, slots
from android.device import hold, save_screenshot, screenshot, tap
from .log import log
from .vision import hp, inventory, item_info, loot_popup, motion
from .wanted import judge, note_unreadable, words

# Chests are opened by holding, not tapping: from some angles a tap leaves the character stuck
# on an obstacle (uw7: the mushroom left of the gold pile), the chest selected but never opened.
CHEST_HOLD_MS = 1000
POPUP_WAIT = 8  # s after the hold until the loot popup shows up
MAX_CHEST_FAILS = 3  # open_chests: no loot popup this many times in a row -> stop
HP_FULL = 98  # wait_still: a full bar reads 99% (vision.hp)
# Potion, Greater Potion (as triglav.potion, which imports this module): never deleted for room.
POTION_ICONS = ("templates/potion.png", "templates/greater_potion.png")


class Failed(Exception):
    pass


class InventoryFull(Exception):
    """name: the wanted item's name (None if unknown); its item info is left open."""
    def __init__(self, msg, name=None):
        super().__init__(msg)
        self.name = name


class LowHp(Exception):
    pass


class HpWatch:
    """on_frame for actions.wait_still: raises LowHp after `reads` reads in a row below hp_min %
    (one misread must not cost the round)."""
    def __init__(self, hp_min=50, reads=2):
        self.hp_min, self.reads, self.low = hp_min, reads, 0

    def __call__(self, img):
        pct = hp.hp(img)
        self.low = self.low + 1 if pct < self.hp_min else 0
        if self.low:
            log(f"  HP {pct}% ({self.low}/{self.reads} below {self.hp_min}%)")
        if self.low >= self.reads:
            raise LowHp(f"HP {pct}%")


def wait_until(seconds, what, fn, interval=0.1):
    """Screenshot every interval s until fn(img) is truthy; returns (value, img), value None
    on timeout."""
    deadline = time.time() + seconds
    while True:
        img = screenshot()
        r = fn(img)
        if r or time.time() > deadline:
            log(f"  {what}: {r}")
            return r or None, img
        time.sleep(interval)


def free_slots(img=None):
    n = 12 - len(inventory.occupied_slots(screenshot() if img is None else img))
    log(f"  {n} free inventory slot(s)")
    return n


def close_info(tag, label, what):
    """After take/discard: the item info must close. Undiscardable items (keys) ignore the
    trash can: close the info, leave the item in the chest."""
    closed, img = wait_until(2, "item info closed", lambda i: not item_info.overlay_open(i))
    if closed:
        files.items_log(f"{tag} {what} {label}")
        return True
    save_screenshot(f"{tag}_noclose.png", img)
    # EMPTY is on the map: a tap there once the info has closed after all walks the character
    # (uw7: onto the star circle), so look again right before it.
    if not item_info.overlay_open(screenshot()):
        log("  item info closed late: no close tap")
        files.items_log(f"{tag} {what} {label}")
        return True
    tap(*actions.EMPTY, "close (no reaction)")
    files.items_log(f"{tag} left {label}")
    return False


def keep_in_bag(name, desc, protect=None):
    """Inventory items never deleted to make room: unreadable names, potions (drunk for room or
    HP), wanted ones (normally locked already) and protect(name) (a farm's own items)."""
    return (not name or "POTION" in words(name) or judge(name, desc)[0]
            or bool(protect and protect(name)))


def delete_for_room(tag, protect=None):
    """Delete an unlocked inventory item (keep_in_bag: not) for a wanted item, from the last slot
    back. Potion slots are not even opened. Returns True once a slot is empty."""
    img = screenshot()
    pots = {s for p in POTION_ICONS
            for s in inventory.icon_slots(img, inventory.load_icon(p), inventory.ROWS_1522)}
    bag = slots.Slots(hold, tap, screenshot, save_screenshot, tag)
    for slot in reversed([s for s in inventory.unlocked_slots(img) if s not in pots]):
        if bag.delete_unless(slot, lambda n, d: keep_in_bag(n, d, protect)):
            return True
    return False


def reopen(name):
    """After a slot detail the loot popup is back: open the same item again."""
    up, img = wait_until(2, "loot popup", loot_popup.visible)
    if not up:
        raise Failed("loot popup gone after a slot detail")
    tap(*actions.LOOT, "loot")
    opened, img = wait_until(1.5, "item info", item_info.overlay_open)
    got = item_info.name(img) if opened else None
    if not opened or (name and got and not slots.same(got, name)):
        raise Failed(f"the loot is {got!r}, not {name!r}")


def handle_item(tag, free, keep_others=False, judge=judge, protect=None, delete=True):
    """Tap the loot and deal with the item: gold is collected by itself; a wanted item (judge:
    triglav.wanted.judge or a stand-in with its signature; an unreadable name counts as wanted) is
    taken and locked (unless protect(name): a farm's own items, e.g. 26f's NPC trade items, are
    neither locked nor deleted); with no slot free, an unlocked item that is not kept
    (keep_in_bag) is deleted for it first (delete=False: never). Anything else is discarded, or
    with keep_others taken while a slot is free (sold later). Returns the free inventory slots
    left; raises InventoryFull (item info left open) for a wanted item without room."""
    tap(*actions.LOOT, "loot")
    opened, img = wait_until(1.5, "item info", item_info.overlay_open)
    if not opened:
        if loot_popup.visible(img):
            raise Failed("item info did not open")
        log("  gold")
        files.items_log(f"{tag} gold")
        return free
    name, img = wait_until(1, "item name", item_info.name)
    desc = item_info.description(img)
    label = items.label(item_info.name_color(img), name)
    log(f"  {label}: {desc!r}")
    keep, why, unreadable = judge(name, desc) if name else (True, "", False)
    if unreadable:
        note_unreadable(tag, label, desc, why, img, save_screenshot)
    elif name:
        log(f"  {'wanted' if keep else 'not wanted'}: {why}")
    if not keep:
        if keep_others and free > 0:
            tap(*actions.TAKE, f"take {label}")
            # Not taken (inventory full after all): left in the chest, no room left.
            return free - 1 if close_info(tag, label, "take") else 0
        tap(*actions.DISCARD, f"discard {label}")
        close_info(tag, label, "discard")
        return free
    found = f"{name or '? (unreadable)'}: {desc}".replace("\n", ", ")
    if free <= 0:
        if delete and delete_for_room(tag, protect):
            reopen(name)
            free = 1
        else:
            if delete and not item_info.overlay_open(screenshot()):
                reopen(name)
            save_screenshot(f"{tag}_full.png", img)
            files.items_log(f"{tag} full, left {label}")
            raise InventoryFull(f"inventory full, left in the chest: {found}", name)
    before = set(inventory.occupied_slots(screenshot()))
    tap(*actions.TAKE, f"take {label}")
    if not close_info(tag, label, "take"):
        raise InventoryFull(f"take did not work (inventory full?), left in the chest: {found}", name)
    save_screenshot(f"{tag}_found.png", img)
    log(f"  found {found}")
    print("found", found)
    if not (protect and name and protect(name)):
        new, _ = wait_until(1, "new slot", lambda i: set(inventory.occupied_slots(i)) - before)
        if not new or len(new) != 1:
            raise Failed(f"{label} taken, but its slot not found ({new})")
        slots.Slots(hold, tap, screenshot, save_screenshot, tag).lock(
            new.pop(), (lambda n: slots.same(n, name)) if name else None)
    return free - 1


def open_chest(tag, x, y, free, what="chest", keep_others=False, spare=0, judge=judge,
               protect=None, delete=True):
    """Hold the chest at (x, y) (the character walks there and opens it) and handle its item.
    Returns (free inventory slots left, True) or (free, False) if no loot popup showed up.
    Raises InventoryFull once there are no free slots left (with keep_others: only for a wanted
    item without room; other items are discarded then; with spare slots, e.g. a potion
    open_chests' make_room can drink: likewise). judge, protect, delete: see handle_item."""
    hold(x, y, CHEST_HOLD_MS, what)
    popup, _ = wait_until(POPUP_WAIT, "loot popup", loot_popup.visible)
    if not popup:
        return free, False
    free = handle_item(tag, free, keep_others, judge, protect, delete)
    if free <= 0 and not keep_others and not spare:
        save_screenshot(f"{tag}_full.png")
        raise InventoryFull("inventory full")
    return free, True


def wait_still(what, timeout, hp_watch, still=motion.STILL, ignore=()):
    """actions.wait_still watching the HP (raises LowHp). Still moving after timeout s: with the HP
    full (>= HP_FULL %) whatever moves does not hurt the character, so go on as if still;
    otherwise tap the heart and wait another timeout s, again and again."""
    while True:
        s = actions.wait_still(timeout, on_frame=hp_watch, still=still, ignore=ignore)
        if s is not None:
            log(f"  still after {s:.0f} s ({what})")
            return
        pct = hp.hp(screenshot())
        if pct >= HP_FULL:
            log(f"  map still moving after {timeout} s, HP {pct}%: go on ({what})")
            return
        log(f"  map still moving after {timeout} s, HP {pct}% ({what})")
        tap(*login.HEART, "heart")


def open_chests(tag, free, still_wait, hp_watch, keep_others=False, still=motion.STILL,
                max_dist=None, ignore=(), make_room=None, spare=None, protect=None, delete=True):
    """Open the chest nearest the character until none is left on screen; before each one, wait
    until no monster is moving (raises LowHp if the HP drops meanwhile). Returns the free
    inventory slots left. still, ignore: see actions.wait_still.
    The free slots are counted on the screenshot before each chest (free is only the fallback
    for the log): gold takes none, and a potion drunk meanwhile (gl4) frees one.
    make_room(img): called when there is a chest to open but no slot is free; returns True if it
    freed one (gl4, 26f drink a potion), then the slots are counted again.
    spare(img): slots make_room could still free (the potions), passed to open_chest so filling
    the last slot does not end the opening (without keep_others). protect, delete: handle_item.
    max_dist: only chests at most this far (px) from where the character stood at the start, so
    a recorded way back still works. The camera follows the character: where that spot is now on
    screen comes from how far the map moved since the first screenshot (actions.camera_offset).
    If that cannot be measured, only chests within max_dist of the character are opened."""
    opened = fails = 0
    first = None
    while fails < MAX_CHEST_FAILS:
        wait_still("before a chest", still_wait, hp_watch, still, ignore)
        img = screenshot()
        free = free_slots(img)
        found = actions.chests(img)
        if max_dist is None:
            log("  chests: " + (" ".join(f"({x}, {y}) {s}" for x, y, s in found) or "none"))
        else:
            if first is None:
                first = img
            d = actions.camera_offset(first, img)
            if d is None:
                log("  map offset since the start unknown: measuring from the character")
                d = (0, 0)
            sx, sy = actions.CHAR[0] + d[0], actions.CHAR[1] + d[1]
            dist = {c: math.hypot(c[0] - sx, c[1] - sy) for c in found}
            log(f"  chests (start at ({sx:.0f}, {sy:.0f}), max {max_dist} px): " + (" ".join(
                f"({x}, {y}) {s} {dist[(x, y, s)]:.0f}px "
                f"{'in' if dist[(x, y, s)] <= max_dist else 'out'}" for x, y, s in found)
                or "none"))
            found = [c for c in found if dist[c] <= max_dist]
        if not found:
            break
        if free <= 0 and make_room and make_room(img):
            img = screenshot()
            free = free_slots(img)
        n = spare(img) if spare else 0
        if n:
            log(f"  +{n} spare slot(s)")
        c = found[0]
        free, ok = open_chest(tag, c[0], c[1], free, f"nearest chest ({c[2]})", keep_others, n,
                              protect=protect, delete=delete)
        if ok:
            opened, fails = opened + 1, 0
        else:
            fails += 1
    log(f"opened {opened} chest(s)")
    files.items_log(f"{tag} opened {opened} chest(s)")
    return free
