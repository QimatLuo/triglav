"""Healing potions in the inventory (gl4, 26f): drink one when the HP is low, or to free a slot.

Potion (heals 100) and Greater Potion (200) are found by their game icons (templates/, copied
from guide/img/x01_144.png and x01_143.png) with inventory.icon_slots. Measured on a real
Potion slot: shape 0.84, centre colour 2; the Greater Potion icon 0.37 / 22 and the Poison icon
(x01_145, must never be drunk) 0.65 / 46 there.
"""
import functools
import time

from . import files
from android.device import check, pause, tap
from .log import log
from .loot import LowHp
from .vision import hp, inventory

POTION = "templates/potion.png"
GREATER = "templates/greater_potion.png"
DRINK_WAIT = 2  # s after tapping until the slot must be empty (make room)


icon = functools.cache(inventory.load_icon)


def slots(img, greater_first=False):
    """Inventory slots holding a Potion or a Greater Potion (Potions first)."""
    a = inventory.icon_slots(img, icon(POTION))
    b = inventory.icon_slots(img, icon(GREATER))
    return b + a if greater_first else a + b


def count(img):
    return len(slots(img))


class Watch:
    """on_frame for loot.open_chests (like loot.HpWatch): below hp_min % a potion is drunk at
    once (the Greater Potion first), at most max_drinks per round (None: no limit); while there
    is none left, `reads` low reads in a row raise LowHp. For `cooldown` s after a drink low
    reads are only logged (the HP takes a moment to come up: 10% -> 46% 1 s later)."""
    def __init__(self, tag, hp_min=50, reads=1, max_drinks=None, cooldown=0):
        self.tag, self.hp_min, self.reads = tag, hp_min, reads
        self.max_drinks, self.cooldown = max_drinks, cooldown
        self.low = self.drunk = 0
        self.until = 0

    def can_drink(self):
        return self.max_drinks is None or self.drunk < self.max_drinks

    def __call__(self, img):
        pct = hp.hp(img)
        if pct >= self.hp_min:
            self.low = 0
            return
        if time.time() < self.until:
            log(f"  HP {pct}% (a potion was just drunk)")
            return
        s = slots(img, greater_first=True) if self.can_drink() else []
        if s:
            self.drunk += 1
            self.low = 0
            self.until = time.time() + self.cooldown
            tap(*s[0], f"drink a potion (HP {pct}%)")
            files.items_log(f"{self.tag} HP {pct}%: potion")
            return
        self.low += 1
        log(f"  HP {pct}% ({self.low}/{self.reads} below {self.hp_min}%, no potion)")
        if self.low >= self.reads:
            raise LowHp(f"HP {pct}%")


def drink_for_room(tag, img, watch=None):
    """Drink a potion (a Potion first) to free its slot. Returns True once the slot is empty
    (within DRINK_WAIT s). With watch (Watch): counts as one of its drinks (gl4: the next low HP
    logs in again)."""
    s = slots(img)
    if not s:
        return False
    tap(*s[0], "drink a potion (inventory full: make room)")
    if watch:
        watch.drunk += 1
    deadline = time.time() + DRINK_WAIT
    while s[0] in check("potion slots", slots):
        if time.time() > deadline:
            log("  the potion is still there")
            return False
        pause(0.3)
    files.items_log(f"{tag} inventory full: potion")
    return True


class MakeRoom:
    """make_room for loot.open_chests: drink_for_room."""
    def __init__(self, tag, watch=None):
        self.tag, self.watch = tag, watch

    def __call__(self, img):
        return drink_for_room(self.tag, img, self.watch)
