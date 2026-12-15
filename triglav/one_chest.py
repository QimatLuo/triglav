"""Farms that log in, walk to one chest and only look at its item (1f, 2f): each round logs in again,
walks to the chest, opens its item info, closes it and pauses; the item is read (OCR) once paused,
and an item the farm wants stops the loop. Shared by the Android farms (farms/1f, farms/2f: a
recorded route, play_round) and the iPhone ones (ios/one_chest.py: an ESP32 script).

Files (FARM = the farm name): FARM.log, FARM.pid (Android), FARM.stop (`touch` it: finish the
current round and stop), FARM_chest.png, FARM_fail.png; items.log lines `FARM seen <item>`.
"""
import sys
import time

from . import files, items, login, loop
from .log import log, log_exception, safely, set_file, set_step, step
from .vision import item_info

LAYOUT = item_info.ANDROID_1522


def read(img, farm, want, flash=False):
    """The item in the screenshot `img` with the item info open (None: never seen) -> the wanted
    item names (empty if none). flash: the screen flashed red (a hit), read with item_info.flashed."""
    if img is None or not item_info.overlay_open(img, LAYOUT):
        # Gold is collected right away: no item info.
        log("item info not open (gold?)")
        files.items_log(f"{farm} gold?")
        return []
    if flash:
        name, desc = item_info.flashed(img, LAYOUT)
    else:
        name, desc = item_info.name(img, LAYOUT), item_info.description(img, LAYOUT)
    label = items.label(item_info.name_color(img, LAYOUT), name)
    log(f"{label}: {desc!r}")
    files.items_log(f"{farm} seen {label}")
    return [name] if name and want(name, desc) else []


def play_round(dev, farm, slot, want, chests):
    """Android: log in, play the recorded route dev.route; chests = {touch number after which the
    item info is open: delay s after that touch is lifted} (the screenshot is taken then, in the
    background: the item info is open only ~0.2 s). Returns the wanted item names found."""
    step(1, f"log in (slot {slot})")
    login.relogin(dev.tap, slot, paused=True)
    step(2, "walk to the chest")
    shots = {}

    def shot(n, delay):
        def take():
            time.sleep(delay)
            shots[n] = img = dev.screenshot()
            dev.save_screenshot(f"{farm}_chest.png", img)
        return take

    dev.play(dev.route, on_release={n: shot(n, d) for n, d in chests.items()})
    step(3, "read the item")
    found = []
    for n in chests:
        if n not in shots:
            log(f"touch {n}: no screenshot")
            continue
        found += read(shots[n], farm, want)
    return found


def run(n, farm, round_):
    """At most n rounds (0: until found) of round_() -> the wanted item names found."""
    stop = f"{farm}.stop"
    loop.stop_requested(stop)
    rounds = 0
    while not n or rounds < n:
        if loop.stop_requested(stop):
            log("=== stop requested")
            break
        rounds += 1
        set_step("-"); log(f"=== round {rounds}")
        found = round_()
        if found:
            set_step("-"); log(f"=== found {', '.join(found)}")
            print("found", *found, sep="\n  ")
            break
    set_step("-"); log(f"=== done ({rounds} round(s))")


def main(farm, round_, save_screenshot, slot=1, pid=True):
    """Command line `[N] [--slot S]` (S defaults to slot): run(N, farm, lambda: round_(S))."""
    set_file(f"{farm}.log")
    a = sys.argv[1:]
    if "--slot" in a:
        i = a.index("--slot")
        slot = int(a[i + 1])
        del a[i:i + 2]
    n = int(a[0]) if a else 0
    loop.catch_signals()
    try:
        if pid:
            with loop.pidfile(f"{farm}.pid"):
                run(n, farm, lambda: round_(slot))
        else:
            run(n, farm, lambda: round_(slot))
    except loop.Interrupted as e:
        set_step("-"); log(f"=== interrupted ({e})")
        return 130
    except Exception:
        log_exception()
        safely(save_screenshot, f"{farm}_fail.png")
        return 1
    return 0
