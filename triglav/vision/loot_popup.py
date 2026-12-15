"""Loot popup: the white ring at the bottom center that appears after a chest opens.

Measured ring brightness: popup 254, item info overlay ~90, plain map <= ~40.
A skipped item keeps its popup up, and opening the next chest replaces the icon without the ring
going away; compare icons (icon_differs) to tell the new loot from the old one.

CLI: sh android/bin/tg triglav.vision.loot_popup [--image F]   exit 0 if the popup is up.
"""
import sys

import cv2
import numpy as np

from . import cli, image

CX, CY = 360, 1135  # 720x1522 (item_info.ANDROID_1522.loot)
THRESHOLD = 200
ICON = (1090, 1180, 315, 405)  # y0, y1, x0, x1
ICON_DIFF = 20  # mean abs pixel difference; same icon ~0, different item icons are far higher


def visible(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Sample the upper arc only; the lower half overlaps the HUD bar.
    angles = np.linspace(np.pi * 1.05, np.pi * 1.95, 40)
    ring = [max(gray[int(CY + r * np.sin(a)), int(CX + r * np.cos(a))] for r in range(70, 86))
            for a in angles]
    return min(ring) >= THRESHOLD


def icon(img):
    y0, y1, x0, x1 = ICON
    return img[y0:y1, x0:x1].copy()


def icon_differs(img, old_icon):
    return old_icon is None or np.abs(icon(img).astype(int) - old_icon.astype(int)).mean() >= ICON_DIFF


def main():
    sys.exit(0 if visible(image(cli().parse_args())) else 1)


if __name__ == "__main__":
    main()
