"""Record the user's touches on the device and play them back exactly (raw evdev events).

    sh android/bin/tg android.macro record FILE    record until Ctrl+C (starts at the first touch)
    sh android/bin/tg android.macro play FILE [FIRST [LAST]]   play FILE once (only touches FIRST..LAST)
    sh android/bin/tg android.macro show FILE      list the touches (time, duration, input coordinates)

The touch panel's own events are read from / written to its /dev/input/eventN node (like
getevent/sendevent, but with exact timing), so the coordinates are raw panel coordinates: no
rotation mapping is needed, and slides, holds and multi-touch are reproduced as recorded.
FILE is text, one event per line: "SECONDS TYPE CODE VALUE" (seconds from the first event).
"""
import glob
import os
import struct
import sys
import threading
import time

from triglav import files, loop
from triglav.log import log, safely

EVENT = struct.Struct("qqHHi")  # struct input_event on arm64: timeval, type, code, value
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOUCH = 0x14A
ABS_MT_SLOT, ABS_MT_TRACKING_ID = 0x2F, 0x39


def touch_device():
    for p in sorted(glob.glob("/sys/class/input/event*/device/name")):
        with open(p) as f:
            if "TouchScreen" in f.read():
                return "/dev/input/" + p.split("/")[4]
    raise RuntimeError("touch screen input device not found")


def record(path):
    """Record touches until interrupted (Ctrl+C / signal), then save them to path."""
    events = []
    fd = os.open(touch_device(), os.O_RDONLY)
    log(f"recording to {path}: touch the screen, Ctrl+C to stop")
    try:
        while True:
            data = os.read(fd, EVENT.size * 64)
            for i in range(0, len(data), EVENT.size):
                sec, usec, typ, code, value = EVENT.unpack_from(data, i)
                if not events:
                    log("first touch: recording started")
                events.append((sec + usec / 1e6, typ, code, value))
    except (KeyboardInterrupt, loop.Interrupted):
        pass
    finally:
        os.close(fd)
    if not events:
        log("nothing recorded")
        return 0
    t0 = events[0][0]
    files.write(path, "".join(f"{t - t0:.6f} {typ} {code} {value}\n" for t, typ, code, value in events))
    downs = sum(1 for _, typ, code, value in events if typ == EV_KEY and code == BTN_TOUCH and value)
    log(f"saved {len(events)} events, {downs} touch(es), {events[-1][0] - t0:.1f} s")
    return len(events)


def load(path):
    text = files.read(path)
    if text is None:
        raise FileNotFoundError(path)
    events = []
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            t, typ, code, value = line.split()
            events.append((float(t), int(typ), int(code), int(value)))
    return events


def touches(events):
    """One-finger touches in the recording: [(start s, end s, [(t, x, y) panel samples])]."""
    out, x, y, cur = [], None, None, None
    for t, typ, code, value in events:
        if typ == EV_ABS and code == 0x35:
            x = value
        elif typ == EV_ABS and code == 0x36:
            y = value
        elif typ == EV_ABS and code == ABS_MT_TRACKING_ID:
            if value >= 0:
                cur = (t, [])
            elif cur:
                out.append((cur[0], t, cur[1]))
                cur = None
        elif typ == EV_SYN and cur is not None and x is not None:
            cur[1].append((t, x, y))
    return out


def show(path):
    """Print the touches in input/screencap coordinates (what tap/hold/screenshots use)."""
    from .touch2input import convert
    for i, (t0, t1, pts) in enumerate(touches(load(path)), 1):
        (_, ax, ay), (_, bx, by) = pts[0], pts[-1]
        a, b = convert(ax, ay), convert(bx, by)
        kind = "tap" if a == b and t1 - t0 < 0.3 else "hold" if a == b else "slide"
        line = f"#{i:<3} {t0:7.2f} s  {t1 - t0:5.2f} s  {kind:5} {a}"
        if kind == "slide":
            line += f" -> {b}"
        print(line)


def touch_point(path, n):
    """Input/screencap coordinates where touch n (as in `show`) starts."""
    from .touch2input import convert
    _, _, pts = touches(load(path))[n - 1]
    return convert(pts[0][1], pts[0][2])


def select(events, first, last):
    """Events of touches first..last (numbered as in `show`; last None = to the end)."""
    out, n = [], 1
    started = False
    for e in events:
        if e[1] == EV_ABS and e[2] == ABS_MT_TRACKING_ID and e[3] >= 0:
            n += started
            started = True
        if first <= n and (last is None or n <= last):
            out.append(e)
    return out


def play(path, what="", on_release=None, first=1, last=None):
    """Play the recorded touches with their original timing (only touches first..last, timed
    from the first of them). If interrupted mid-touch, every finger is lifted before the
    exception propagates (so the game does not see a stuck touch).
    on_release: {touch number (as in `show`, from 1): fn}; fn runs in a background thread right
    after that touch is lifted, so it does not delay the rest of the recording. play returns
    after these threads are done."""
    events = select(load(path), first, last)
    if events:
        t0 = events[0][0]
        events = [(t - t0, *e) for t, *e in events]
    span = f"touches {first}-{last or 'end'}" if first > 1 or last else ""
    log(f"play {path} {span} ({events[-1][0]:.1f} s) {what}".replace("  ", " ").rstrip()
        if events else f"play {path}: empty")
    on_release = on_release or {}
    threads = []
    released = first - 1
    fd = os.open(touch_device(), os.O_WRONLY)
    slots = set()  # slots with a finger down
    slot = 0
    try:
        start = time.monotonic()
        batch = b""
        fire = []
        for t, typ, code, value in events:
            delay = start + t - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            batch += EVENT.pack(0, 0, typ, code, value)
            if typ == EV_ABS and code == ABS_MT_SLOT:
                slot = value
            elif typ == EV_ABS and code == ABS_MT_TRACKING_ID:
                (slots.discard if value < 0 else slots.add)(slot)
                if value < 0:
                    released += 1
                    if released in on_release:
                        fire.append(on_release[released])
            if typ == EV_SYN:  # a report is written at once, never split
                os.write(fd, batch)
                batch = b""
                for fn in fire:
                    th = threading.Thread(target=safely, args=(fn,))
                    th.start()
                    threads.append(th)
                fire = []
        if batch:
            os.write(fd, batch)
    finally:
        if slots:
            lift = b"".join(EVENT.pack(0, 0, EV_ABS, c, v) for s in slots
                            for c, v in ((ABS_MT_SLOT, s), (ABS_MT_TRACKING_ID, -1)))
            os.write(fd, lift + EVENT.pack(0, 0, EV_KEY, BTN_TOUCH, 0) + EVENT.pack(0, 0, EV_SYN, 0, 0))
            log(f"  lifted {len(slots)} finger(s)")
        os.close(fd)
        for th in threads:
            th.join()


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("record", "play", "show") or len(a) > (4 if a[0] == "play" else 2):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    if a[0] == "show":
        show(a[1])
        return 0
    loop.catch_signals()
    if a[0] == "record":
        return 0 if record(a[1]) else 1
    try:
        play(a[1], first=int(a[2]) if len(a) > 2 else 1, last=int(a[3]) if len(a) > 3 else None)
    except loop.Interrupted as e:
        log(f"interrupted ({e})")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
