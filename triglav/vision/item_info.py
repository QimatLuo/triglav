"""Item info overlay (shown after tapping the loot popup): is it open, and OCR of the name.
Also the item detail on the trade screen (long-press an inventory slot): name and lock state.

CLI: sh android/bin/tg triglav.vision.item_info [--detail] [--image F]
Prints the name and its color, then the description lines if any; exit 1 if the overlay is not
open or no name was recognized. --detail: the trade screen's item detail, prints
"NAME COLOR (locked|unlocked)".
"""
import re
import sys
from dataclasses import dataclass

import cv2
import numpy as np

from . import cli, image, ocr



@dataclass(frozen=True)
class Layout:
    """Where the overlay's parts are on the screenshot. ANDROID (= ANDROID_1522, shared with the iPhone)
    is the default of every function."""
    name_roi: tuple  # y range of the name line under the item icon
    desc_roi: tuple  # y range below the name, for items with a description
    take: tuple  # white ring of the "take" button, present on the item info overlay
    take_r: range  # its radii
    loot: tuple  # white ring of the loot popup, which overlaps the take button area
    loot_r: range


ANDROID_1920 = Layout(name_roi=(245, 320), desc_roi=(330, 1400),
                 take=(360, 1575), take_r=range(48, 54), loot=(360, 1530), loot_r=range(70, 86))
# wm size 720x1522, the layout shared with the iPhone (ios.device.screenshot converts to it): the name
# stays at the top, the buttons are anchored to the bottom (measured on iPhone screenshots: take ring
# fully white at y 1180).
ANDROID_1522 = Layout(name_roi=(245, 320), desc_roi=(330, 1050),
                      take=(360, 1180), take_r=range(48, 54), loot=(360, 1135), loot_r=range(70, 86))
ANDROID = ANDROID_1522
# Text can be colored (white, rarity colors like light blue, yellow/red stats), so both
# regions threshold the brightest channel instead of gray.
NAME_TH = 150
DESC_TH = 120


def ring_values(gray, center, radii, a0, a1, n):
    cx, cy = center
    return np.array([max(gray[int(cy + r * np.sin(a)), int(cx + r * np.cos(a))] for r in radii)
                     for a in np.linspace(a0, a1, n)])


def rings(img, L=ANDROID):
    """(share of white take-ring samples, loot ring min, loot ring max)."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    take = ring_values(gray, L.take, L.take_r, np.pi * 1.1, np.pi * 1.9, 36)
    loot = ring_values(gray, L.loot, L.loot_r, np.pi * 1.05, np.pi * 1.95, 40)
    return float(np.mean(take >= 200)), int(loot.min()), int(loot.max())


def overlay_open(img, L=ANDROID):
    # The map has white lines in NAME_ROI that OCR reads as garbage, so check the buttons
    # first (the discard button is greyed out for keys, so it can't be used).
    # Measured: take ring fully white (r 49-52) on the overlay; loot ring 90-98 on the overlay
    # (1f, 26f, uw7), popup 254, plain map anywhere from 2 to 196 (outside Gilbeez's house
    # 75-176). With the inventory full the take ring is not white, so the evenly dimmed loot
    # ring also counts.
    take, lo, hi = rings(img, L)
    return bool((take >= 0.8 and lo < 200) or (lo >= 80 and hi <= 110))


def _binarize(img, y0, y1, th):
    # Text is light on a dark overlay; tesseract prefers dark text on white.
    _, b = cv2.threshold(img[y0:y1].max(axis=2), th, 255, cv2.THRESH_BINARY_INV)
    return b


def _read_name(img, L=ANDROID):
    # The bag icon before the name is read as a stray symbol such as "@"; drop it.
    n = re.sub(r"^\W+\s*", "", ocr(_binarize(img, *L.name_roi, NAME_TH), 7))
    return n or None


def name(img, L=ANDROID):
    """Item name, or None if the overlay is not open / nothing was read."""
    return _read_name(img, L) if overlay_open(img, L) else None


def name_color(img, L=ANDROID):
    """Rarity from the name's color: "white" (common), "blue" (rare), "purple" (unique), or
    "?H/S" (median hue/saturation) for anything else; None if there is no name text.
    Same place on the loot overlay and the trade screen's detail; only call it when one is open.
    Measured median of the bright pixels (OpenCV hue 0-180): white S ~9; blue H ~98, S ~129.
    Purple is not measured yet: its hue range is a guess."""
    roi = img[L.name_roi[0]:L.name_roi[1]]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[roi.max(axis=2) > NAME_TH]
    if len(hsv) < 100:
        return None
    h, s, _ = np.median(hsv, axis=0)
    if s < 60:
        return "white"
    if 85 <= h <= 115:
        return "blue"
    if 120 <= h <= 165:
        return "purple"
    return f"?{h:.0f}/{s:.0f}"


def detail_lock(img):
    """Item detail on the trade screen (long-press an inventory slot): True if the item is
    locked, False if not, None if the detail is not open.
    Measured: white pixels of the lock icon body ~800-875 (detail closed: 84); right side of
    the shackle, which is open when unlocked: locked ~45, unlocked 0."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if (gray[192:226, 486:530] > 200).sum() < 500:
        return None
    return bool((gray[190:200, 515:526] > 200).sum() >= 20)


def detail_name(img):
    """Item name on the trade screen's item detail (same place as on the overlay), or None if
    the detail is not open / nothing was read. The category icon before the name may be read as
    a stray character such as "4"."""
    return _read_name(img) if detail_lock(img) is not None else None


def description(img, L=ANDROID):
    desc = _binarize(img, *L.desc_roi, DESC_TH)
    return ocr(desc, 6) if (desc == 0).sum() > 200 else ""


def _otsu(img, y0, y1):
    _, b = cv2.threshold(img[y0:y1].min(axis=2), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return b


def flashed(img, L=ANDROID):
    """(name, description) when a hit flashes the screen red: the red channel of the background is
    above NAME_TH, so the fixed thresholds read nothing. Otsu on the darkest channel instead
    (measured on a flashed iPhone frame: text ~116, background ~62; also reads normal frames).
    Only for a frame known to have the item info open."""
    n = re.sub(r"^\W+\s*", "", ocr(_otsu(img, *L.name_roi), 7))
    return n or None, ocr(_otsu(img, *L.desc_roi), 6)


def main():
    ap = cli()
    ap.add_argument("--detail", action="store_true", help="trade screen item detail")
    args = ap.parse_args()
    img = image(args)
    if args.detail:
        locked, n = detail_lock(img), detail_name(img)
        if locked is None:
            sys.exit(1)
        print(n, name_color(img), "(locked)" if locked else "(unlocked)")
        return
    n = name(img)
    if not n:
        print("no name: take %.2f, loot ring %d-%d" % rings(img), file=sys.stderr)
        sys.exit(1)
    print(n, name_color(img))
    d = description(img)
    if d:
        print(d)


if __name__ == "__main__":
    main()
