"""Convert a Developer options > Pointer location coordinate, read while touching the physical
touchscreen, into the input/screencap coordinate. Physical touches show up in panel
(rotation 0) coordinates, while input and screencap use the rotated logical display.

CLI: sh android/bin/tg android.touch2input X Y   -> prints "X' Y'"
Only rotations 0 and 180 were checked on the device; 90/270 follow Android's convention.
"""
import re
import sys

from .device import shell


def convert(x, y):
    rot = re.search(r"mDisplayRotation=ROTATION_(\d+)", shell("/system/bin/am", "stack", "list"))
    size = re.search(r"Physical size: (\d+)x(\d+)", shell("/system/bin/wm", "size"))
    if not rot or not size:
        raise SystemExit("cannot read rotation/size")
    w, h = int(size[1]), int(size[2])
    return {
        0: (x, y),
        90: (y, w - x),
        180: (w - x, h - y),
        270: (h - y, x),
    }[int(rot[1])]


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: sh android/bin/tg android.touch2input X Y")
    print(*convert(int(sys.argv[1]), int(sys.argv[2])))


if __name__ == "__main__":
    main()
