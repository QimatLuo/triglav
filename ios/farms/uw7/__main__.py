"""iPhone uw7 farm: the Android uw7 farm (farms/uw7, see its AGENTS.md) driven on the iPhone. See
ios/AGENTS.md (ESP32).

    ./ios/run.sh uw7 [N]      at most N rounds (default: until the inventory is full)

Start (and end): in game, standing at the uw7 entrance (no login: a login does not land near uw7).
The rounds are farms/uw7's: its code and the shared triglav.actions / triglav.loot run with their
device I/O rebound to the iPhone (screenshots in the 720x1522 layout, touches through tap_ui &co),
the recorded routes replaced by ESP32 Switch Control scripts (ROUTE, EXIT), and the game-world
coordinates moved down WORLD_DY (the iPhone draws the world lower than the UI, see ios/AGENTS.md).
On any failure (and when the inventory is full) the game is paused, then the farm stops.
`touch ios/out/uw7.stop` finishes the current round and stops; Ctrl+C stops now.
Log: ios/out/uw7.log; screenshots: ios/out/uw7_*.png.
"""
import importlib
import os
import sys
import time
from types import SimpleNamespace

from ios import device, esp32
from triglav import actions, login, loop, loot
from triglav.log import log, log_exception, safely, set_file, set_step

u = importlib.import_module("farms.uw7.__main__")

ROUTE = "a"  # uw7 entrance -> back of the room (a big circle around the star circle)
EXIT = "b"  # below the gold pile -> out of uw7 and in again (back at the entrance)
# The iPhone draws the game world 46 px lower than Android in the 720x1522 layout (the UI is the
# same): measured with the entrance template, (100, 476) here, (100, 430) on Android.
WORLD_DY = 46
# Waiting for a script to finish: the camera (= the character) has moved, then stood still
# (actions.camera_shift <= STILL_PX between screenshots) for PLAY_STILL s, at least PLAY_MIN s
# after the trigger. A loading screen (EXIT) does not line up with the frame before: moving.
PLAY_MIN = {ROUTE: 0, EXIT: 0}
PLAY_STILL = 2.0
PLAY_TIMEOUT = 60
SHOT_TRIES = 3

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_paused = False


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


def tap(x, y, what=""):
    global _paused
    device.tap_ui(x, y, what)
    if (x, y) == login.PAUSE:
        _paused = True


def play(script, what=""):
    """Run an ESP32 script and wait until it is done (see PLAY_*)."""
    log(f"ESP32 script {script} {what}".rstrip() + ": " + esp32.once(script))
    t0 = time.monotonic()
    prev = screenshot()
    moved = still_since = None
    while True:
        img = screenshot()
        t = time.monotonic() - t0
        d = actions.camera_shift(prev, img)
        prev = img
        if d > actions.STILL_PX:
            if moved is None:
                log(f"  moving at +{t:.1f} s")
            moved, still_since = t, None
        elif still_since is None:
            still_since = t
        if moved is not None and still_since is not None and t - still_since >= PLAY_STILL \
                and t >= PLAY_MIN[script]:
            log(f"  script {script} done: still from +{still_since:.1f} s (last move +{moved:.1f} s)")
            return
        if t > PLAY_TIMEOUT:
            raise loot.Failed(f"script {script}: not done after {PLAY_TIMEOUT} s"
                              f" ({'never moved' if moved is None else f'last move +{moved:.1f} s'})")


def rebind():
    """Point farms/uw7 and the shared modules it uses at the iPhone."""
    for m in (actions, loot, u):
        m.screenshot = screenshot
    loot.save_screenshot = u.save_screenshot = save_screenshot
    actions.tap = loot.tap = u.tap = tap
    actions.swipe = device.swipe_ui
    loot.hold = device.hold_ui
    u.macro = SimpleNamespace(play=play)
    u.ROUTE, u.EXIT = ROUTE, EXIT
    for name in ("STAR", "PILE", "ENTRANCE"):
        setattr(u, name, os.path.join(ROOT, getattr(u, name)))
    actions.CHEST = os.path.join(ROOT, actions.CHEST)
    actions.CHAR = (actions.CHAR[0], actions.CHAR[1] + WORLD_DY)
    x0, y0, x1, y1 = actions.CHEST_ROI
    actions.CHEST_ROI = (x0, y0 + WORLD_DY, x1, y1 + WORLD_DY)
    u.ENTRANCE_AT = (u.ENTRANCE_AT[0], u.ENTRANCE_AT[1] + WORLD_DY)
    u.PILE_HOME = (u.PILE_HOME[0], u.PILE_HOME[1] + WORLD_DY)


def stop_paused(why):
    set_step("-")
    log(f"=== {why}")
    safely(save_screenshot, "uw7_fail.png")
    if not _paused:
        safely(tap, *login.PAUSE, "pause")


def main():
    set_file("uw7.log")
    a = sys.argv[1:]
    if "--slot" in a:  # accepted like the other iOS farms; uw7 never logs in
        i = a.index("--slot")
        del a[i:i + 2]
    n = int(a[0]) if a else 0
    rebind()
    loop.catch_signals()
    try:
        u.run(n)
    except loot.InventoryFull as e:
        print(e)
        stop_paused(str(e))
    except loop.Interrupted as e:
        set_step("-"); log(f"=== interrupted ({e})")
        return 130
    except (loot.Failed, actions.PanelError) as e:
        stop_paused(f"failed: {e}")
        return 1
    except Exception:
        log_exception()
        stop_paused("failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
