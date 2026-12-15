"""Stats side panel (opened by swiping right from the ||| handle at the left edge): XP, Gold and
Kills at the bottom. The panel updates live while it is open.

A row is read as a whole ("XP 428"): only the open panel has the label there, so a read value
also means the panel is open. Readable 0.3 s after the swipe (the panel is still fading in).

CLI: sh android/bin/tg triglav.vision.stats [--image F]   prints the rows; exit 1 if the panel is closed.
"""
import re
import sys

import cv2

from . import cli, image, ocr

ROWS = {"XP": 998, "Gold": 1060, "Kills": 1122}  # text center y (720x1522)
HALF = 28
X0, X1 = 25, 690


def value(img, label="XP"):
    y = ROWS[label]
    _, bw = cv2.threshold(img[y - HALF:y + HALF, X0:X1].max(axis=2), 150, 255,
                          cv2.THRESH_BINARY_INV)
    out = ocr(bw, 7, label + "0123456789")
    m = re.fullmatch(rf"{label}\s*(\d+)", out)
    return int(m.group(1)) if m else None


def is_open(img):
    return value(img) is not None


def main():
    img = image(cli().parse_args())
    found = {label: value(img, label) for label in ROWS}
    print(" ".join(f"{k} {v}" for k, v in found.items()))
    sys.exit(0 if found["XP"] is not None else 1)


if __name__ == "__main__":
    main()
