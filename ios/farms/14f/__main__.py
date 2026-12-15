"""iPhone 14f farm: hunt for UHA ring parts and Darkthorn (triglav/uha.py WANT_NAMES) in the two chests on 14F. See
ios/AGENTS.md (ESP32) and farms/14f/AGENTS.md (the Android farm: targets and limits).

    ./ios/run.sh 14f [N] [--slot S] [--exit-test]   at most N rounds (default 0: until done),
                                                    logging in with save slot S (default 2);
                                                    --exit-test: every round counts as found

Start: the pause menu open. Each round: the shared login (triglav/login.py) up to the save slot, then
the ESP32 runs Switch Control script WALK (Start, close the event popup, 15F -> 14F, open both chests
and their item info, take, pause). Screenshots are taken all the time: the UHA ring parts are counted
in the inventory of each (triglav/uha.py; the most seen before the first item info), the ones with
the item info open are kept, then read once the game is paused. A wanted item (a ring part only while
fewer than NEED) runs script EXIT (Resume, back to 15F, which saves the game); the farm waits for 15F,
then pauses. NEED of each part (counted, plus the ones found and saved): done, stop. WALK still on 15F
at the first screenshot failed (the event popup swallowed the walk): wait for its pause, do the round
again (not counted in N). `touch ios/out/14f.stop` finishes the current
round and stops; Ctrl+C stops now. Log: ios/out/14f.log; screenshots: 14f_chest1/2.png.
"""
import sys
import time

import cv2
import numpy as np

from ios import esp32
from ios.device import save_screenshot, screenshot, tap_ui
from triglav import files, items, login, loop, uha
from triglav.log import log, log_exception, safely, set_file, set_step, step
from triglav.vision import floor, item_info
from triglav.wanted import words

STOP = "14f.stop"
WALK = "a"
EXIT = "b"
LAYOUT = item_info.ANDROID_1522
# Measured 2026-12-26 (s after WALK, which now starts with Start and closing the event popup): in game
# on 15F by +3.4, bubbles +16.3 and +18.3, paused +19.3.
# s after WALK before screenshotting; by then WALK is on 14F (the inventory is counted there). The
# event popup sometimes comes after WALK's recorded heart tap, stays open and swallows the walk: the
# first screenshot still reads 15F (see ios/AGENTS.md).
SHOT_DELAY = 15
WINDOW = 14  # s after WALK: frames from then on are saved (14f_win<+s>.jpg) when fewer than 2 item infos are seen
MIN_DONE = 15  # still before this is standing by the chests, not the pause
DONE_TIMEOUT = 35  # not still by then: something went wrong
# Paused: frames are identical (mean diff 0.0); standing idle in game is 0.1-0.2, walking > 0.5.
STILL_DIFF = 0.05
STILL_FOR = 1.0
GAP = 1.0  # s without the item info: the next item info open is the next chest
KEEP = 10  # frames kept per chest
EXIT_FLOOR = 15
EXIT_WAIT = 25  # s after EXIT until 15F must be read top left (measured +9.7)
SAVE_WAIT = 2  # s on 15F before pausing


def _small(img):
    return cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (180, 380), interpolation=cv2.INTER_AREA).astype(np.int16)


def watch():
    """After WALK, once paused: the frames with the item info open, grouped by chest
    ([(t of the first, [frames])]), and the ring parts counted in each frame ([(t, {name: count}, img)]).
    None if WALK did not leave 15F (WALK still plays to its pause: waits for it)."""
    t0 = time.monotonic()
    time.sleep(SHOT_DELAY)
    chests = []
    counts = []
    window = []
    first = True
    failed = False
    last_open = None
    prev = still_since = None
    while True:
        t = time.monotonic() - t0
        if t > DONE_TIMEOUT:
            raise RuntimeError(f"screen not still {DONE_TIMEOUT} s after the trigger")
        try:
            img = screenshot()
        except OSError as e:
            log(f"  screenshot failed at +{t:.1f} s: {e}")
            prev = still_since = None
            continue
        if first and floor.floor(img) == EXIT_FLOOR:
            # WALK leaves 15F before SHOT_DELAY; still on it: the event popup came after WALK's
            # heart tap and swallowed the walk
            log(f"  still on floor {EXIT_FLOOR} at +{t:.1f} s: script {WALK} failed (14f_walkfail.png), waiting for its pause")
            safely(save_screenshot, "14f_walkfail.png", img)
            failed = True
        first = False
        if failed:
            pass
        elif t >= WINDOW:
            window.append((t, img))
        if item_info.overlay_open(img, LAYOUT):
            if last_open is None or t - last_open > GAP:
                chests.append((t, []))
                log(f"  item info {len(chests)} open at +{t:.1f} s")
            if len(chests[-1][1]) < KEEP:
                chests[-1][1].append(img)
            last_open = t
        else:
            have = uha.count(img)
            if any(have.values()):
                counts.append((t, have, img))
        small = _small(img)
        if prev is not None and float(np.abs(small - prev).mean()) < STILL_DIFF:
            still_since = still_since if still_since is not None else t
        else:
            still_since = None
        prev = small
        if still_since is not None and t - still_since >= STILL_FOR and t > MIN_DONE:
            log(f"  still from +{still_since:.1f} s")
            return None if failed else (chests, counts, window)


def inventory(counts, before):
    """The ring parts in the saved inventory ({name: count}): the most of each counted before the
    first item info (dimmed frames, e.g. the event popup, count fewer; later the chests add some)."""
    have = {name: 0 for name in uha.PARTS.values()}
    best = None
    for t, c, img in counts:
        if before is not None and t >= before:
            break
        if sum(c.values()) > sum(have.values()):
            best = (t, img)
        for name, n in c.items():
            have[name] = max(have[name], n)
    where = f" at +{best[0]:.1f} s" if best else " (no frame with any)"
    log("inventory" + where + ": " + ", ".join(f"{name} {n}" for name, n in have.items()))
    if best:
        safely(save_screenshot, "14f_inventory.png", best[1])
    return have


def round_(slot):
    """Returns (the wanted item names found (empty if none), the ring parts in the saved inventory);
    None if WALK failed."""
    step(1, f"log in (slot {slot})")
    login.relogin(tap_ui, slot, paused=True, start=False)
    step(2, f"ESP32 script {WALK}: Start, 14F chests")
    log(esp32.once(WALK))
    watched = watch()
    if watched is None:
        return None
    chests, counts, window = watched
    step(3, "read the items")
    # The loading screen and Switch Control's cursor circles can pass overlay_open (and OCR reads
    # 3+ letters on the map): only an item info with the name of a known item counts (a chest whose
    # frames were all hit flashes or misread is skipped; its screenshot is kept).
    real = []
    for i, (t, frames) in enumerate(chests, 1):
        hit = next((j for j, f in enumerate(frames) if uha.readable(f, LAYOUT)
                    and items.type_of(item_info.name(f, LAYOUT))), None)
        if hit is None:
            log(f"item info {i}: {len(frames)} frame(s), no readable name: skipped (14f_skip{i}.png)")
            safely(save_screenshot, f"14f_skip{i}.png", frames[0])
        else:
            real.append((t, frames, hit))
    have = inventory(counts, real[0][0] if real else None)
    for _ in range(len(real), 2):
        log("item info not seen (gold?)")
        files.items_log("14f gold?")
    if len(real) < 2:
        for t, img in window:
            ok, jpg = cv2.imencode(".jpg", img)
            safely(files.write, f"14f_win{t:05.2f}.jpg", jpg.tobytes())
        log(f"saved {len(window)} frame(s) from +{WINDOW} s: 14f_win*.jpg")
    found = []
    for i, (_, frames, hit) in enumerate(real, 1):
        path = f"14f_chest{i}.png"
        img = frames[hit]
        safely(save_screenshot, path, img)
        name = item_info.name(img, LAYOUT)
        desc = item_info.description(img, LAYOUT)
        label = items.label(item_info.name_color(img, LAYOUT), name)
        log(f"{path}: {len(frames)} frame(s), read {hit}: {label}: {desc!r}")
        files.items_log(f"14f seen {label}")
        if not uha.wanted(name):
            continue
        done = uha.have_enough_of(name, have)
        if done:
            log(f"{path}: already have {uha.NEED} {done}")
            continue
        found.append(name)
    return found, have


def add_found(have, found):
    """Count the ring parts found (saved by EXIT) in have."""
    for name in found:
        padded = f" {' '.join(words(name).split())} "
        for part in have:
            if f" {part} " in padded:
                have[part] += 1


def exit_():
    """Back to 15F (saves) and pause there, ready for the next log in."""
    step(4, f"ESP32 script {EXIT}: back to 15F")
    log(esp32.once(EXIT))
    deadline = time.monotonic() + EXIT_WAIT
    while True:
        try:
            f = floor.floor(screenshot())
        except OSError as e:
            log(f"  screenshot failed: {e}")
            f = None
        if f == EXIT_FLOOR:
            break
        if time.monotonic() > deadline:
            raise RuntimeError(f"floor {EXIT_FLOOR} not reached {EXIT_WAIT} s after script {EXIT} (floor {f})")
        time.sleep(0.3)
    log(f"floor {f}")
    login.pause(SAVE_WAIT, "(saving)")
    tap_ui(*login.PAUSE, "pause")
    login.pause(1)


def run(n, slot, exit_test):
    loop.stop_requested(STOP)
    rounds = fails = 0
    while not n or rounds < n:
        if loop.stop_requested(STOP):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        result = round_(slot)
        if result is None:
            rounds -= 1
            fails += 1
            set_step("-"); log(f"=== script {WALK} failed ({fails} in a row): again")
            continue
        fails = 0
        found, have = result
        if exit_test and not found:
            found = ["(--exit-test)"]
        if found:
            set_step("-"); log(f"=== found {', '.join(found)}")
            print("found", *found, sep="\n  ")
            exit_()
            add_found(have, found)
        if uha.enough(have):
            set_step("-"); log(f"=== done: {uha.NEED} of each ring part")
            print("done:", *(f"{name} {n}" for name, n in have.items()), sep="\n  ")
            break
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main():
    set_file("14f.log")
    a = sys.argv[1:]
    slot = 2
    if "--slot" in a:
        i = a.index("--slot")
        slot = int(a[i + 1])
        del a[i:i + 2]
    exit_test = "--exit-test" in a
    if exit_test:
        a.remove("--exit-test")
    n = int(a[0]) if a else 0
    loop.catch_signals()
    try:
        run(n, slot, exit_test)
    except loop.Interrupted as e:
        set_step("-"); log(f"=== interrupted ({e})")
        return 130
    except Exception:
        log_exception()
        safely(save_screenshot, "14f_fail.png")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
