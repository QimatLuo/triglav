"""Inventory slot detail (long-press a slot; on the map too, not only in the shop): read the
item, lock it, delete it (comet's ticket swap, gl1's chests). See "背包格子的細節畫面" in
farms/comet/AGENTS.md (measured 2027-01-02).

The device is passed in (triglav does not import android): Slots(hold, tap, screenshot, save).
Every tap on the detail (lock, trash, close) is only made once the detail is seen open with the
expected item: on the map the lock and close taps walk the character, and the trash can is next
to the lightning button. With a chest's item info open a long-press still opens the detail (it
replaces the item info; once closed, the loot popup is back and can be tapped again).
"""
import time

from . import files, items
from .log import log
from .vision import inventory, item_info
from .wanted import words

HOLD_MS = 1000
LOCK = (506, 200)
TRASH = (627, 1175)  # red; grey while locked. No confirmation: the detail closes, the slot is empty
CLOSE = (360, 800)  # an empty spot (actions.EMPTY)
WAIT = 2  # s for the detail to show up or go away
# The arrows at (95, 1175), (280, 1175) move the item between slots: never tapped.


class Failed(Exception):
    pass


def same(a, b):
    return " ".join(words(a or "").split()) == " ".join(words(b or "").split())


class Slots:
    def __init__(self, hold, tap, screenshot, save, tag):
        self.hold, self.tap, self.screenshot, self.save, self.tag = hold, tap, screenshot, save, tag

    def _wait(self, what, fn, seconds=WAIT):
        deadline = time.time() + seconds
        while True:
            img = self.screenshot()
            r = fn(img)
            if r or time.time() > deadline:
                log(f"  {what}: {r}")
                return r, img
            time.sleep(0.1)

    def _fail(self, msg, img=None):
        self.save(f"{self.tag}_slot_fail.png", img)
        raise Failed(msg)

    def open(self, slot, expect=None):
        """Long-press the slot until its detail is open. expect(name): the item must be this one
        (read up to 3 times; else the detail is closed and Failed raised). Returns
        (name, items.label, locked); name may be None without expect."""
        self.hold(*slot, HOLD_MS, f"slot {slot}")
        opened, img = self._wait("slot detail", lambda i: item_info.detail_lock(i) is not None)
        if not opened:
            self._fail(f"no detail for slot {slot}", img)
        name = item_info.detail_name(img)
        for _ in range(2):
            if expect is None or (name and expect(name)):
                break
            time.sleep(0.2)
            img = self.screenshot()
            name = item_info.detail_name(img)
        locked = item_info.detail_lock(img)
        label = items.label(item_info.name_color(img), name)
        log(f"  detail {label} ({'locked' if locked else 'unlocked'})")
        if expect is not None and not (name and expect(name)):
            self.save(f"{self.tag}_slot_fail.png", img)
            self.close()
            raise Failed(f"slot {slot} holds {name!r}")
        return name, label, locked

    def set_lock(self, locked):
        """The detail is open: tap the lock until it shows locked (True) / unlocked."""
        for _ in range(2):
            state = item_info.detail_lock(self.screenshot())
            if state is None:
                raise Failed("detail closed while (un)locking")
            if state == locked:
                return
            self.tap(*LOCK, "lock" if locked else "unlock")
            ok, _ = self._wait("locked" if locked else "unlocked",
                               lambda i: item_info.detail_lock(i) == locked, 1)
            if ok:
                return
        raise Failed(f"lock did not switch to {locked}")

    def close(self):
        if item_info.detail_lock(self.screenshot()) is None:
            return
        self.tap(*CLOSE, "close the detail")
        closed, img = self._wait("detail closed", lambda i: item_info.detail_lock(i) is None)
        if not closed:
            self._fail("detail did not close", img)

    def lock(self, slot, expect=None):
        """Lock the item in slot (expect: see open). Returns its name."""
        name, label, locked = self.open(slot, expect)
        if not locked:
            self.set_lock(True)
            files.items_log(f"{self.tag} lock {label}")
        self.close()
        return name

    def delete(self, slot, expect=None, unlock=False):
        """Delete the item in slot (expect: see open). A locked item is only deleted with unlock
        (else the detail is closed and False returned). Returns True once the slot is empty."""
        _, label, locked = self.open(slot, expect)
        if locked:
            if not unlock:
                self.close()
                return False
            self.set_lock(False)
        return self._trash(slot, label)

    def delete_unless(self, slot, keep):
        """Delete the unlocked item in slot unless keep(name, description) (name None: not
        readable) is true. Returns True once the slot is empty, False if kept (detail closed)."""
        name, label, locked = self.open(slot)
        desc = item_info.description(self.screenshot()) if name else ""
        if locked or keep(name, desc):
            log(f"  keep {label}" + (" (locked)" if locked else ""))
            self.close()
            return False
        return self._trash(slot, label)

    def _trash(self, slot, label):
        # Right before the trash: the detail must still be open (else it is the lightning button).
        if item_info.detail_lock(self.screenshot()) is not False:
            self._fail("detail not open / still locked before the trash")
        self.tap(*TRASH, f"trash {label}")
        gone, img = self._wait("deleted", lambda i: item_info.detail_lock(i) is None
                               and slot not in inventory.occupied_slots(i))
        if not gone:
            self._fail(f"{label} not deleted", img)
        files.items_log(f"{self.tag} delete {label}")
        return True
