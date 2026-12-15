"""iPhone farms that log in, walk to one chest and only look at its item (ios/farms/1f, 2f): the
shared loop of triglav/one_chest.py with the walk done by an ESP32 Switch Control script (walk to
the chest, open it and its item info, close it, pause). See ios/AGENTS.md.

Screenshots are taken all the time until the screen is still (paused); every one that looks like
item info (it is open ~0.3 s) is kept. The Switch Control grey circles also pass
item_info.overlay_open, so only frames within the farm's time window count, and once paused only
one whose name is a known item (items.type_of; a hit flashes the screen red: item_info.flashed).
"""
import time

import cv2
import numpy as np

from ios import esp32
from ios.device import save_screenshot, screenshot, tap_ui
from triglav import items, login, one_chest
from triglav.vision import item_info
from triglav.log import log, safely, step

LAYOUT = one_chest.LAYOUT
# The item info is open < 0.4 s at a time that depends on the script: each farm gives its window
# (s after the trigger, as returned by screenshot()); overlay_open outside it (the walk) is ignored.
# 1F: item info +8.8..+9.2, paused +10. 2F: item info +9.23 (bubble +8.97, closing +9.42), paused +10.0;
# overlay_open also fired at +3.7 and +6.5 while walking.
DONE_TIMEOUT = 25  # not still by then: something went wrong
# Paused: frames are identical (mean diff 0.0); standing idle in game is 0.1-0.2, walking > 0.5.
STILL_DIFF = 0.05
STILL_FOR = 1.0


def _small(img):
    return cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (180, 380), interpolation=cv2.INTER_AREA).astype(np.int16)


def watch(item_at):
    """After the trigger, once paused: (the screenshots that look like item info
    (item_info.overlay_open) within item_at = (from, to) s, all the screenshots within it)."""
    t0 = time.monotonic()
    frames = []
    window = []
    prev = None
    still_since = None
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
        if item_at[0] <= t <= item_at[1]:
            window.append((t, img))
        if item_info.overlay_open(img, LAYOUT):
            if item_at[0] <= t <= item_at[1]:
                frames.append(img)
                log(f"  item info? at +{t:.2f} s")
            else:
                log(f"  item info? at +{t:.2f} s: outside {item_at[0]}..{item_at[1]} s, ignored")
        small = _small(img)
        if prev is not None and float(np.abs(small - prev).mean()) < STILL_DIFF:
            still_since = still_since if still_since is not None else t
        else:
            still_since = None
        prev = small
        # Still at the start (before the script moves) does not count: wait for the item info or
        # the time it would have shown.
        if still_since is not None and t - still_since >= STILL_FOR and (frames or t > item_at[1]):
            log(f"  still from +{still_since:.1f} s")
            return frames, window


def round_(farm, script, slot, want, item_at):
    """Returns the wanted item names found (empty if none)."""
    step(1, f"log in (slot {slot})")
    login.relogin(tap_ui, slot, paused=True)
    step(2, f"ESP32 script {script}: walk to the chest")
    log(esp32.once(script))
    frames, window = watch(item_at)
    step(3, "read the item")
    # A frame with a known item name; one flashed red by a hit is read with item_info.flashed.
    for flash in (False, True):
        for i, f in enumerate(frames):
            name = item_info.flashed(f, LAYOUT)[0] if flash else item_info.name(f, LAYOUT)
            if items.type_of(name):
                if flash:
                    log(f"frame {i}: flashed (hit)")
                safely(save_screenshot, f"{farm}_chest.png", f)
                return one_chest.read(f, farm, want, flash)
    for i, f in enumerate(frames):
        log(f"frame {i}: no known item name: skipped ({farm}_skip{i}.png)")
        safely(save_screenshot, f"{farm}_skip{i}.png", f)
    # Gold, or the item info fell between two screenshots: keep the window to tell which.
    log(f"no item info: {len(window)} screenshot(s) in the window saved as {farm}_win<+s>.png")
    for t, f in window:
        safely(save_screenshot, f"{farm}_win{t:05.2f}.png", f)
    return one_chest.read(None, farm, want)


def main(farm, script, want, item_at, slot=2):
    """Command line `[N] [--slot S]` (S defaults to slot). No item info within item_at: gold."""
    return one_chest.main(farm, lambda s: round_(farm, script, s, want, item_at), save_screenshot, slot,
                          pid=False)
