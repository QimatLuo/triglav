"""iPhone gl1 farm: the Android gl1 farm (farms/gl1, see its AGENTS.md) driven on the iPhone. See
ios/AGENTS.md.

    ./ios/run.sh gl1 [N] [--kills-ok]      N chest rounds (default: forever); --kills-ok: see farms/gl1

Start (and end): Gilbeez's shop is open, as on Android. gl1 has no recorded route (every walk is a
fixed hold), so its code and the shared triglav.actions / shop / potion run unchanged with their
device I/O rebound to the iPhone (screenshots in the 720x1522 layout, touches through tap_ui &co)
and the game-world coordinates moved down WORLD_DY (the iPhone draws the world lower than the UI).
`touch ios/out/gl1.stop` finishes the current round (sells) and stops; Ctrl+C stops now.
Log: ios/out/gl1.log; screenshots: ios/out/gl1_*.png.
"""
import importlib
import os
import sys
import time

from ios import device
from triglav import actions, potion, shop
from triglav.log import log

g = importlib.import_module("farms.gl1.__main__")

# Same as ios/farms/uw7: the world is 46 px lower than on Android in the 720x1522 layout.
WORLD_DY = 46
# gl1's walking holds (Android 720x1522) -> iPhone (still 720x1522 layout). The character and
# Gilbeez are WORLD_DY lower. The exit corridor keeps its direction from the character but stays at
# Android's y (moved down it would get close to the heart button row, which does not walk).
HOLDS = {
    (200, 1049): (218, 1049),  # exit corridor: same direction from CHAR (360, 641 + 46)
    (210, 465): (210, 465 + WORLD_DY),  # back through the door
    (600, 251): (600, 251 + WORLD_DY),  # Gilbeez
}
SHOT_TRIES = 3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def screenshot():
    """device.screenshot, retried: the pod's screenshot connection drops now and then."""
    for i in range(SHOT_TRIES):
        try:
            return device.screenshot()
        except OSError as e:
            log(f"  screenshot failed ({i + 1}/{SHOT_TRIES}): {e}")
            time.sleep(0.5)
    return device.screenshot()


def save_screenshot(path, img=None):
    device.save_screenshot(path, screenshot() if img is None else img)


def check(what, fn, *args, **kwargs):
    log(f"screenshot -> {what}")
    result = fn(screenshot(), *args, **kwargs)
    log(f"  result: {result}")
    return result


def walk(x, y, ms, what=""):
    """gl1's holds on the game world (HOLDS)."""
    device.hold_ui(*HOLDS[(x, y)], ms, what)


def rebind():
    """Point farms/gl1 and the shared modules it uses at the iPhone."""
    for m in (actions, shop, g):
        m.screenshot = screenshot
    for m in (shop, potion, g):
        m.check = check
    for m in (actions, shop, potion, g):
        m.tap = device.tap_ui
    g.save_screenshot = shop.save_screenshot = save_screenshot
    actions.swipe = device.swipe_ui
    shop.hold = device.hold_ui  # long press on an inventory slot (UI)
    g.hold = walk
    actions.CHEST = os.path.join(ROOT, actions.CHEST)
    potion.POTION = os.path.join(ROOT, potion.POTION)
    potion.GREATER = os.path.join(ROOT, potion.GREATER)
    actions.CHAR = (actions.CHAR[0], actions.CHAR[1] + WORLD_DY)
    x0, y0, x1, y1 = actions.CHEST_ROI
    actions.CHEST_ROI = (x0, y0 + WORLD_DY, x1, y1 + WORLD_DY)


def main():
    rebind()
    return g.main()


if __name__ == "__main__":
    sys.exit(main())
