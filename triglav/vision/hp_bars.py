"""HP bars over monsters in a fight.

Looks at the whole play area (y 150-1450, full width). The bar is a horizontal run in one row:
a red or yellow (skull icon) fill, and a grey empty part. Measured in gl1: fill >= 60 px in a
fight, clear <= ~10; grey 0 when clear. The bar flickers with the fight animation, but some part
of it is always there while it lasts. Grey is only counted by callers that know the floor has
no grey (dungeon walls may be grey).

CLI: sh android/bin/tg triglav.vision.hp_bars [--image F]   prints the measurement; exit 0 if a
red/yellow bar is there.
"""
import sys
from collections import namedtuple

import numpy as np

from . import cli, image

AREA = slice(150, 1450)
BAR_MIN = 60  # red/yellow fill
GREY_MIN = 30  # empty part of the bar
# find(): fill + grey of a bar (uw7: 112-161 px), max gap between them, min bar height (rows)
BAR_TOTAL = 80
FILL_GAP = 3
BAR_ROWS = 3


class Bars(namedtuple("Bars", "red yellow grey")):
    def __bool__(self):
        """A red or yellow fill (grey not counted)."""
        return self.red >= BAR_MIN or self.yellow >= BAR_MIN

    @property
    def grey_bar(self):
        return self.grey >= GREY_MIN

    def __str__(self):
        return f"red {self.red} yellow {self.yellow} grey {self.grey}"


def longest_run(mask, min_len):
    best = 0
    for row in mask:
        if row.sum() < min_len:
            continue
        d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        best = max(best, int((ends - starts).max()))
    return best


def measure(img):
    """Bars(red, yellow, grey): longest run of each color in one row of the play area."""
    b, g, r = (img[AREA][..., i].astype(int) for i in range(3))
    red = longest_run((r > 180) & (g < 90) & (b < 90), BAR_MIN)
    yellow = longest_run((r > 200) & (g > 160) & (b < 80), BAR_MIN)
    grey = longest_run((abs(r - g) < 12) & (abs(g - b) < 12) & (r > 80) & (r < 130), GREY_MIN)
    return Bars(red, yellow, grey)


def runs(row):
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    return zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist())


def find(img):
    """Bars that are still there however little HP is left: [(x, y, fill px, bar px)].
    measure() misses a bar once its fill is shorter than BAR_MIN, and other yellow on screen
    (effects, the left edge) reaches ~54 px. Here a bar is a red/yellow fill directly followed
    by the grey empty part (fill + grey >= BAR_TOTAL), or a full fill >= BAR_MIN, with the same
    shape in >= BAR_ROWS consecutive rows that overlap horizontally."""
    b, g, r = (img[AREA][..., i].astype(int) for i in range(3))
    fill = ((r > 180) & (g < 90) & (b < 90)) | ((r > 200) & (g > 160) & (b < 80))
    grey = (abs(r - g) < 12) & (abs(g - b) < 12) & (r > 80) & (r < 130)
    out, open_ = [], []  # open_: [x0, x1, first row, rows, fill] continued from the last row
    for y in range(fill.shape[0]):
        row = []
        if fill[y].any():
            grey_starts = {s: e for s, e in runs(grey[y])}
            for s, e in runs(fill[y]):
                ge = next((grey_starts[x] for x in range(e, e + FILL_GAP + 1) if x in grey_starts), None)
                end = ge if ge is not None and ge - s >= BAR_TOTAL else e
                if end > e or e - s >= BAR_MIN:
                    row.append([s, end, y, 1, e - s])
        continued = set()
        for c in row:
            for i, o in enumerate(open_):
                if i not in continued and \
                        min(c[1], o[1]) - max(c[0], o[0]) >= 0.8 * min(c[1] - c[0], o[1] - o[0]):
                    c[2], c[3], c[4] = o[2], o[3] + 1, max(c[4], o[4])
                    continued.add(i)
                    break
        out += [o for i, o in enumerate(open_) if i not in continued and o[3] >= BAR_ROWS]
        open_ = row
    out += [o for o in open_ if o[3] >= BAR_ROWS]
    return [(x0, y0 + AREA.start, f, x1 - x0) for x0, x1, y0, _, f in out]


def main():
    img = image(cli().parse_args())
    m = measure(img)
    bars = find(img)
    print(f"{bool(m)} ({m})")
    print(f"find: {len(bars)} bar(s) {bars}")
    sys.exit(0 if bars else 1)


if __name__ == "__main__":
    main()
