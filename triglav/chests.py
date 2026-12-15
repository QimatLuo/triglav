"""Open every closed chest on screen, reading each item: tap the chest nearest the character,
open the loot, OCR the item name and description, then take it if wanted (the shared list in
triglav/wanted.py), otherwise discard it. Items that can't be discarded (keys) are skipped, i.e.
left in the chest. Repeats until
no chest is left on screen or MAX chests are opened; does not move the camera to find more.
If loot is already waiting when it starts, that is handled first.

CLI: sh android/bin/tg triglav.chests [MAX (20)]
"take|discard|skip [color] <name>" (or "gold") goes to stdout, "chests take|discard|left
[color] (type) <name>" (or "chests gold") to items.log; progress goes to stderr.
Stops with exit 1 (screenshot last_fail.png) after 3 chest taps without new loot, an unreadable
item, or an overlay that does not close.
"""
import sys
import time

from . import actions, files, items
from android.device import save_screenshot, screenshot, tap
from .log import log
from .wanted import judge, note_unreadable
from .vision import floor, item_info, loot_popup


def wait_for(seconds, pred):
    """Poll screenshots (1 s apart) until pred(img) is true."""
    for _ in range(seconds):
        if pred(screenshot()):
            return True
        time.sleep(1)
    return False


def info_closed(seconds):
    """Poll until the item info overlay is gone (it fades out)."""
    for _ in range(seconds):
        time.sleep(1)
        if not item_info.overlay_open(screenshot()):
            return True
    return False


def fail(msg):
    save_screenshot("last_fail.png")
    log(f"{msg} (see last_fail.png)")
    sys.exit(1)


def run(max_chests=20):
    # On 29F the chest on the red base holds the 29th Floor Key; skip it.
    skip_red = floor.floor(screenshot()) == 29
    count = fails = 0
    action = ""
    skipped_icon = None
    while count < max_chests:
        # A skipped item's popup stays up; opening the next chest replaces its icon in place.
        if action != "skip" and loot_popup.visible(screenshot()):
            log("loot already waiting")
        else:
            c = actions.nearest_chest(screenshot(), skip_red)
            if not c:
                log("no more chests")
                break
            log(f"chest at {c[0]} {c[1]} (score {c[2]})")
            tap(c[0], c[1])
            if action == "skip":
                ok = wait_for(12, lambda img: loot_popup.visible(img)
                              and loot_popup.icon_differs(img, skipped_icon))
            else:
                ok = wait_for(12, loot_popup.visible)
            if not ok:
                fails += 1
                log(f"no new loot after tapping {c[0]} {c[1]} ({fails}/3)")
                if fails >= 3:
                    fail("giving up")
                continue
            fails = 0

        tap(*actions.LOOT)
        name = color = None
        desc = ""
        for _ in range(3):
            time.sleep(1)
            img = screenshot()
            name = item_info.name(img)
            if name:
                color = item_info.name_color(img)
                desc = item_info.description(img)
                break
        if not name:
            # Gold is collected as soon as the loot is tapped: no item info, and the popup is gone.
            if not loot_popup.visible(screenshot()):
                action = "gold"
                print("gold")
                files.items_log("chests gold")
                count += 1
                continue
            fail("item info not recognized")

        action, btn = "take", actions.TAKE
        keep, why, unreadable = judge(name, desc)
        if unreadable:
            note_unreadable("chests", items.label(color, name), desc, why, img, save_screenshot)
        else:
            log(f"{'wanted' if keep else 'not wanted'}: {why}")
        if not keep:
            action, btn = "discard", actions.DISCARD
        tap(*btn)
        if action == "discard" and not info_closed(2):
            # Undiscardable items (e.g. keys) ignore the trash button; leave them in the chest.
            action = "skip"
            tap(*actions.EMPTY)
            if info_closed(5):
                img = None
                for _ in range(5):
                    img = screenshot()
                    if loot_popup.visible(img):
                        break
                    time.sleep(1)
                else:
                    fail("popup of skipped item not found")
                skipped_icon = loot_popup.icon(img)
        if not info_closed(5):
            fail(f"item info still open after {action}")
        print(f"{action} [{color}] {name}")
        files.items_log(f"chests {'left' if action == 'skip' else action} {items.label(color, name)}")
        count += 1
    log(f"opened {count} chest(s)")


def main():
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 20)


if __name__ == "__main__":
    main()
