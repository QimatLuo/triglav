"""Floor number in the top-left HUD. Unreadable (None) for a moment while changing floors.

CLI: sh android/bin/tg triglav.vision.floor [--image F]   prints the floor; exit 1 if unreadable.
"""
import sys

import cv2

from . import cli, image, ocr

ROI = (30, 100, 10, 110)  # y0, y1, x0, x1
# The number is white: threshold the darkest channel. The brightest one let colored backgrounds in
# (the gold pillar top behind "15" at the 15F login spot read as "5" at 150; the bright planks on 10F
# were noise at 150, 180+ read it).
THRESHOLDS = (200, 180)


def floor(img):
    y0, y1, x0, x1 = ROI
    roi = img[y0:y1, x0:x1].min(axis=2)
    for th in THRESHOLDS:
        _, bw = cv2.threshold(roi, th, 255, cv2.THRESH_BINARY_INV)
        out = ocr(bw, 7, "0123456789")
        if out.isdigit():
            return int(out)
    return None


def main():
    f = floor(image(cli().parse_args()))
    if f is None:
        sys.exit(1)
    print(f)


if __name__ == "__main__":
    main()
