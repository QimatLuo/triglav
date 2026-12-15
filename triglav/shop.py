"""Selling at a vendor (gl1, gl4): the trade screen must be open. Every unlocked item is sold,
except wanted ones (the shared list in triglav/wanted.py), which are locked instead, and items
whose name cannot be read (kept rather than risk selling a wanted one). `tag` (the farm) prefixes
the items.log lines.
"""
import time

from . import actions, files, items
from android.device import check, hold, pause, save_screenshot, screenshot, tap
from .log import log, step
from .vision import inventory, item_info
from .wanted import judge, note_unreadable

OPEN_WAIT = 5  # s: the trade screen may open a moment after the hold on the vendor ends


class Failed(Exception):
    pass


def slots_if_shop_open(img):
    """(occupied, unlocked) inventory slots, or None if the shop is not open."""
    if not inventory.vendor_open(img):
        return None
    return len(inventory.occupied_slots(img)), inventory.unlocked_slots(img)


def item_detail(img):
    locked = item_info.detail_lock(img)
    if locked is None:
        return None
    return locked, item_info.detail_name(img), item_info.name_color(img), \
        item_info.description(img)


def sell_or_lock(tag, x, y):
    """Open the item's detail: wanted items are locked (also shown on the slot), the rest are
    sold. Returns 1 if the item was sold."""
    hold(x, y, 1000, "item detail")
    d = check("item detail (locked, name, color, description)", item_detail)
    if d is None:
        raise Failed("item detail did not open")
    locked, name, color, desc = d
    label = items.label(color, name)
    keep = False
    if name:
        keep, why, unreadable = judge(name, desc)
        if unreadable:
            note_unreadable(tag, label, desc, why, None, save_screenshot)
        else:
            log(f"  {'wanted' if keep else 'not wanted'}: {why}")
    if name and "POTION" in name.upper().split():
        # A locked potion cannot be drunk: neither lock nor sell it.
        log(f"not selling or locking a potion: {name!r}, locked {locked}")
    elif keep:
        if not locked:
            tap(*actions.LOCK, "lock")
            pause(0.3)
            if not check("locked", item_info.detail_lock):
                raise Failed(f"could not lock {name}")
        files.items_log(f"{tag} lock {label}")
    elif name and not locked:
        tap(*actions.SELL, f"sell {label}")
        files.items_log(f"{tag} sell {label}")
        return 1
    else:
        # Unreadable name: keep it rather than risk selling a wanted item.
        log(f"not selling: name {name!r}, locked {locked}")
    tap(*actions.CLOSE_DETAIL, "close the item detail")
    pause(0.3)
    return 0


def sell(tag, n=1, keep=None):
    """Step n: wait for the trade screen, sell or lock every unlocked item. Prints "sold N".
    keep(img): slots to leave alone (e.g. gl4's potions). Returns (number sold, free inventory
    slots after selling)."""
    step(n, "sell")
    deadline = time.time() + OPEN_WAIT
    while (s := check("shop open + (occupied, unlocked slots)", slots_if_shop_open)) is None:
        if time.time() > deadline:
            raise Failed("shop is not open")
        pause(0.5, "shop not open yet")
    occupied, slots = s
    if keep:
        kept = set(keep(screenshot()))
        if kept:
            log(f"  keeping {sorted(kept)}")
        slots = [s for s in slots if s not in kept]
    sold = 0
    for x, y in slots:
        sold += sell_or_lock(tag, x, y)
    if slots:
        files.items_log(f"{tag} sell {sold} item(s)")
    print(f"sold {sold}")
    free = len(inventory.ROWS) * len(inventory.COLS) - occupied + sold
    log(f"{free} free inventory slot(s)")
    return sold, free
