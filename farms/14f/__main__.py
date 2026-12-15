"""14f farm loop: hunt for UHA ring parts and Darkthorn (triglav/uha.py WANT_NAMES) in the two chests on 14F. See AGENTS.md in this directory.

    sh android/bin/tg 14f [N] [--slot S] [--exit-test]   at most N rounds (default: until done),
                                           logging in with save slot S (default 1); --exit-test: every
                                           round counts as found (tests the exit route; saves the loot)

Needs wm size 720x1522 (the layout shared with the iPhone). Start: the pause menu open.
Each round logs in again with fixed taps (triglav/login.py), then, standing on 15F, counts the UHA
ring parts in the saved inventory (triglav/uha.py NEED of each: done, stop). Then it plays the recorded walk
(15F -> 14F, walk in, open both chests and their item info, pause) without stopping: monsters
attack while standing there. Screenshots of the item info are taken in the background at the
touches in CHESTS; once the game is paused, their item names and descriptions are read (OCR). A
wanted item (a ring part only while fewer than uha.NEED) plays the exit route (back to 15F, which saves
the game) and the loop goes on; without it, it stops. `touch 14f.stop` finishes the current round
and stops; `kill $(cat 14f.pid)` stops now (any finger still down is lifted). Log: 14f.log;
screenshots: 14f_chest1/2.png, 14f_inventory.png (when done).
"""
import contextlib
import os
import sys
import time
from types import SimpleNamespace

import cv2

from android import macro
from triglav import files, items, login, loop, uha
from android.device import save_screenshot, screenshot, tap
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import floor, inventory, item_info

STOP = "14f.stop"
# Recorded at wm size 720x1522 from the 15F login spot (right after triglav.login): 15F -> 14F, walk
# in, open both chests and their item info (tapping take), pause.
ROUTE = "farms/14f/walk.ev"
# Starts where ROUTE ends (by the chests on 14F, paused): Resume, walk back to 15F (the game saves
# there). No pause at the end: a tap at the screen edge was recorded as a slide onto the map.
# exit_() waits for 15F itself and pauses (the next round then starts with the pause menu open).
EXIT = "farms/14f/exit.ev"
EXIT_FLOOR = 15
EXIT_WAIT = 20  # s after EXIT until 15F must be read top left
SAVE_WAIT = 2  # s on 15F before pausing (pausing during the floor change was ignored)
# Touch number in ROUTE (`sh android/bin/tg android.macro show farms/14f/walk.ev`) that opens a
# chest's item info -> screenshot file. The item info is only open for a moment (the next touch
# closes it 0.1-0.3 s later), so screenshots are taken back to back for DEVICE.burst s from the
# moment the touch is lifted; the first one with the item info open and a readable name is used
# (a hit flashes the screen red: the name is not readable on it).
CHESTS = {4: "14f_chest1.png", 7: "14f_chest2.png"}
# Everything that depends on the device: taps, the routes and how they are played, screenshots (in
# the 720x1522 layout). play(route, on_release={touch number: fn}) runs fn after that touch.
DEVICE = SimpleNamespace(tap=tap, route=ROUTE, exit=EXIT, play=macro.play, screenshot=screenshot,
                         save_screenshot=save_screenshot, burst=0.6)
LAYOUT = item_info.ANDROID_1522
ROWS = inventory.ROWS_1522


def log_in(dev, slot):
    """Log in again; returns the ring parts in the saved inventory ({name: count})."""
    step(1, f"log in (slot {slot})")
    login.relogin(dev.tap, slot, paused=True)
    img = dev.screenshot()
    have = uha.count(img, ROWS)
    log(f"floor {floor.floor(img)}, inventory: "
        + ", ".join(f"{name} {n}" for name, n in have.items()))
    if uha.enough(have):
        safely(dev.save_screenshot, "14f_inventory.png", img)
    return have


def exit_(dev):
    """Walk back to 15F (saves) and pause there, ready for the next log in."""
    step(4, "exit")
    dev.play(dev.exit, "(back to 15F, saves)")
    deadline = time.monotonic() + EXIT_WAIT
    while (f := floor.floor(dev.screenshot())) != EXIT_FLOOR:
        if time.monotonic() > deadline:
            raise RuntimeError(f"floor {EXIT_FLOOR} not reached after {dev.exit} (floor {f})")
        time.sleep(0.5)
    log(f"floor {f}")
    login.pause(SAVE_WAIT, "(saving)")
    dev.tap(*login.PAUSE, "pause")
    login.pause(1)


def save_frames(path, frames):
    """Every burst frame as 14f_chestN_I.jpg (only the last round is kept), to check afterwards that
    "item info not open" really was gold. Written after the route, with the game paused."""
    base = os.path.splitext(path)[0]
    for i, img in enumerate(frames):
        ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        files.write(f"{base}_{i}.jpg", jpg.tobytes())
    for i in range(len(frames), 20):
        with contextlib.suppress(FileNotFoundError):
            os.remove(f"{base}_{i}.jpg")


def round_(dev, have):
    """Returns the wanted item names found (empty if none)."""
    step(2, "route")
    bursts = {}

    def burst(path):
        def take():
            frames = bursts[path] = []
            end = time.monotonic() + dev.burst
            while not frames or time.monotonic() < end:
                frames.append(dev.screenshot())
        return take

    dev.play(dev.route, on_release={n: burst(p) for n, p in CHESTS.items()})
    step(3, "read the items")
    found = []
    for path in CHESTS.values():
        frames = bursts.get(path) or []
        if not frames:
            log(f"{path}: no screenshot")
            continue
        safely(save_frames, path, frames)
        opened = [i for i, f in enumerate(frames) if item_info.overlay_open(f, LAYOUT)]
        hit = uha.readable_frame(frames, LAYOUT)
        log(f"{path}: {len(frames)} frame(s), item info in {opened}, read frame {hit}")
        img = frames[hit or 0]
        safely(dev.save_screenshot, path, img)
        if hit is None:
            # Gold is collected right away: no item info.
            log(f"{path}: item info not open (gold?)")
            files.items_log("14f gold?")
            continue
        name = item_info.name(img, LAYOUT)
        desc = item_info.description(img, LAYOUT)
        label = items.label(item_info.name_color(img, LAYOUT), name)
        log(f"{path}: {label}: {desc!r}")
        files.items_log(f"14f seen {label}")
        if not uha.wanted(name):
            continue
        done = uha.have_enough_of(name, have)
        if done:
            log(f"{path}: already have {uha.NEED} {done}")
            continue
        found.append(name)
    return found


def run(n, dev=DEVICE, slot=1, exit_test=False):
    if not CHESTS:
        raise RuntimeError("CHESTS is empty: set the touch numbers that open the item info")
    loop.stop_requested(STOP)
    rounds = 0
    while not n or rounds < n:
        if loop.stop_requested(STOP):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        have = log_in(dev, slot)
        if uha.enough(have):
            set_step("-"); log(f"=== done: {uha.NEED} of each ring part")
            print("done:", *(f"{name} {n}" for name, n in have.items()), sep="\n  ")
            break
        found = round_(dev, have)
        if exit_test and not found:
            found = ["(--exit-test)"]
        if found:
            set_step("-"); log(f"=== found {', '.join(found)}")
            print("found", *found, sep="\n  ")
            if not os.path.exists(dev.exit):
                log(f"no {dev.exit}: stop here")
                break
            exit_(dev)
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main(dev=DEVICE):
    set_file("14f.log")
    a = sys.argv[1:]
    slot = 1
    if "--slot" in a:
        i = a.index("--slot")
        slot = int(a[i + 1])
        del a[i:i + 2]
    exit_test = "--exit-test" in a
    if exit_test:
        a.remove("--exit-test")
    n = int(a[0]) if a else 0
    loop.catch_signals()
    with loop.pidfile("14f.pid"):
        try:
            run(n, dev, slot, exit_test)
        except loop.Interrupted as e:
            set_step("-"); log(f"=== interrupted ({e})")
            return 130
        except Exception:
            log_exception()
            safely(dev.save_screenshot, "14f_fail.png")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
