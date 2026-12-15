"""Inventory slots (12, bottom of the screen) that hold an unlocked item.

Measured: empty slot std <= ~10, occupied >= ~63; white pixels in the lock corner:
locked ~340, item art (e.g. Disk digits) <= ~94.

icon_slots: slots showing a game icon (32x32 RGBA, as in guide/img; drawn 3x = 96x96 in a
slot). Shape (TM_CCOEFF_NORMED) is not enough: the 4 ring jewels differ only in the gem colour
(UHA Jewel vs the others 0.80-0.94, the real slot 0.80-0.87 because of a sub-pixel offset), so
the mean colour of the icon's centre must also match (UHA Jewel slot 5 off, other jewels >= 40).
The ring base icon scores <= 0.20 against every other ring icon.

CLI: sh android/bin/tg triglav.vision.inventory [--vendor] [--icon F] [--1522] [--image F]
Prints "x y" per unlocked item. --vendor: exit 1 unless the trade screen is open.
--icon F: prints "x y score centre-diff" per slot showing icon F instead.
--1522: the 720x1522 layout (ROWS_1522; only for --icon so far).
"""
import sys

import cv2
import numpy as np

from . import cli, image

# wm size 720x1522 (shared with the iPhone): the inventory is anchored to the bottom, 398 px higher
# than at 720x1920 (1705, 1825).
ROWS_1522 = (1307, 1427)
ROWS = ROWS_1522
COLS = (62, 181, 300, 419, 538, 657)
EMPTY_STD = 30
LOCK_WHITE = 200
ICON = 96
ICON_SHAPE = 0.6
ICON_CENTRE = 20
CENTRE = slice(33, 63)  # icon pixels whose mean colour is compared (the gem of a ring jewel)


def vendor_open(img):
    """The trade screen shows a yellow Gold bar above the inventory (y 1135-1240), between the
    "Gold" label and the amount."""
    b, g, r = img[1145:1230, 150:500].reshape(-1, 3).mean(axis=0)
    return bool(r > 180 and g > 150 and b < 100)


def occupied_slots(img):
    return [(x, y) for y in ROWS for x in COLS
            if img[y - 40:y + 40, x - 40:x + 40].std() >= EMPTY_STD]


def unlocked_slots(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return [(x, y) for x, y in occupied_slots(img)
            if (gray[y + 20:y + 50, x + 28:x + 58] > 220).sum() < LOCK_WHITE]


def load_icon(path):
    """A game icon (32x32 RGBA) as it is drawn in a slot: 96x96 BGR on black."""
    a = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if a is None:
        raise FileNotFoundError(path)
    a = cv2.resize(a, (ICON, ICON), interpolation=cv2.INTER_NEAREST)
    return (a[:, :, :3] * (a[:, :, 3:4] / 255.0)).astype(np.uint8)


def icon_scores(img, icon, rows=ROWS):
    """[(x, y, shape score, centre colour difference)] for every slot."""
    want = icon[CENTRE, CENTRE].reshape(-1, 3).mean(axis=0)
    out = []
    for y in rows:
        for x in COLS:
            crop = img[y - 56:y + 56, x - 56:x + 56]
            _, score, _, (dx, dy) = cv2.minMaxLoc(cv2.matchTemplate(crop, icon, cv2.TM_CCOEFF_NORMED))
            got = crop[dy:dy + ICON, dx:dx + ICON][CENTRE, CENTRE].reshape(-1, 3).mean(axis=0)
            out.append((x, y, score, float(np.abs(got - want).max())))
    return out


def icon_slots(img, icon, rows=ROWS):
    """Slots showing icon (load_icon)."""
    return [(x, y) for x, y, score, diff in icon_scores(img, icon, rows)
            if score >= ICON_SHAPE and diff <= ICON_CENTRE]


def main():
    ap = cli()
    ap.add_argument("--vendor", action="store_true")
    ap.add_argument("--icon")
    ap.add_argument("--1522", dest="l1522", action="store_true")
    args = ap.parse_args()
    img = image(args)
    if args.vendor and not vendor_open(img):
        sys.exit(1)
    if args.icon:
        for x, y, score, diff in icon_scores(img, load_icon(args.icon),
                                          ROWS_1522 if args.l1522 else ROWS):
            hit = score >= ICON_SHAPE and diff <= ICON_CENTRE
            print(x, y, f"{score:.2f}", f"{diff:.0f}", "<-" if hit else "")
        return
    for x, y in unlocked_slots(img):
        print(x, y)


if __name__ == "__main__":
    main()
