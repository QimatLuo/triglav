"""One finger held on the touch screen and moved while it is down (raw evdev events, like macro),
for walking with steering: the character walks toward the finger as long as it is held.

    with Finger() as f:
        f.at(x, y)      # down (first call) or move, in input/screencap coordinates
        ...
                        # lifted on exit, also when interrupted

Coordinates: wm size 720x1522 centred on the 720x1920 panel, rotation 180 (see AGENTS.md):
panel x = 720 - x, panel y = 1920 - 199 - y.
"""
import os
import struct

from .macro import ABS_MT_TRACKING_ID, BTN_TOUCH, EV_ABS, EV_KEY, EV_SYN, touch_device

EVENT = struct.Struct("qqHHi")
ABS_X, ABS_Y = 0x00, 0x01
ABS_MT_TOUCH_MAJOR, ABS_MT_WIDTH_MAJOR = 0x30, 0x32
ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 0x35, 0x36
PANEL_W, PANEL_H, TOP = 720, 1920, 199
TRACKING_ID = 4242


def panel(x, y):
    return PANEL_W - int(x), PANEL_H - TOP - int(y)


class Finger:
    def __init__(self):
        self.fd = None
        self.down = False

    def __enter__(self):
        self.fd = os.open(touch_device(), os.O_WRONLY)
        return self

    def __exit__(self, *exc):
        try:
            self.up()
        finally:
            os.close(self.fd)

    def _write(self, *events):
        os.write(self.fd, b"".join(EVENT.pack(0, 0, *e) for e in events) + EVENT.pack(0, 0, EV_SYN, 0, 0))

    def at(self, x, y):
        px, py = panel(x, y)
        pos = ((EV_ABS, ABS_MT_POSITION_X, px), (EV_ABS, ABS_MT_POSITION_Y, py))
        if self.down:
            self._write(*pos, (EV_ABS, ABS_X, px), (EV_ABS, ABS_Y, py))
            return
        self._write((EV_ABS, ABS_MT_TRACKING_ID, TRACKING_ID), *pos, (EV_ABS, ABS_MT_TOUCH_MAJOR, 16),
                    (EV_ABS, ABS_MT_WIDTH_MAJOR, 16), (EV_KEY, BTN_TOUCH, 1),
                    (EV_ABS, ABS_X, px), (EV_ABS, ABS_Y, py))
        self.down = True

    def up(self):
        if self.down:
            self._write((EV_ABS, ABS_MT_TRACKING_ID, -1), (EV_KEY, BTN_TOUCH, 0))
            self.down = False
