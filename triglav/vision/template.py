"""Template matching (cv2.TM_CCOEFF_NORMED) with neighbour suppression.

CLI: sh android/bin/tg triglav.vision.template TEMPLATE [--threshold 0.5] [--max 10]
         [--nearest [--center X Y]] [--roi X0 Y0 X1 Y1] [--skip-red] [--image F]
Prints one "x y score" line per match (center, tap coordinates); exit 1 if none.
"""
import sys

import cv2

from . import cli, image

_cache = {}


def load(path):
    if path not in _cache:
        tpl = cv2.imread(path, cv2.IMREAD_COLOR)
        if tpl is None:
            raise FileNotFoundError(path)
        _cache[path] = tpl
    return _cache[path]


def find(img, template, threshold=0.5, max_matches=10, roi=None, skip_red=False,
         nearest=None):
    """Matches as [(x, y, score)], best first.
    roi=(x0, y0, x1, y1) keeps matches whose center is inside; nearest=(x, y) keeps only the
    match closest to that point; skip_red drops matches standing on a red base."""
    tpl = load(template) if isinstance(template, str) else template
    res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    th, tw = tpl.shape[:2]
    matches = []
    while len(matches) < max_matches:
        _, score, _, (x, y) = cv2.minMaxLoc(res)
        if score < threshold:
            break
        matches.append((x + tw // 2, y + th // 2, round(float(score), 3)))
        # Suppress neighbours so the same object is not reported twice.
        res[max(0, y - th // 2):y + th // 2 + 1, max(0, x - tw // 2):x + tw // 2 + 1] = -1
    if roi:
        x0, y0, x1, y1 = roi
        matches = [m for m in matches if x0 <= m[0] <= x1 and y0 <= m[1] <= y1]
    if skip_red:
        matches = [m for m in matches if not on_red_base(img, m[0], m[1])]
    if nearest and matches:
        cx, cy = nearest
        matches = [min(matches, key=lambda m: (m[0] - cx) ** 2 + (m[1] - cy) ** 2)]
    return matches


def on_red_base(img, x, y):
    # Measured red ratio around the chest: red base ~0.30, other chests <= ~0.04.
    box = img[max(0, y - 15):y + 40, max(0, x - 60):x + 60].astype(int)
    b, g, r = box[..., 0], box[..., 1], box[..., 2]
    return ((r > 90) & (r - g > 35) & (r - b > 35)).mean() > 0.15


def main():
    ap = cli()
    ap.add_argument("template")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--max", type=int, default=10)
    ap.add_argument("--nearest", action="store_true", help="only the match closest to --center")
    ap.add_argument("--center", type=int, nargs=2, metavar=("X", "Y"), help="default: screen center")
    ap.add_argument("--roi", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--skip-red", action="store_true")
    args = ap.parse_args()
    img = image(args)
    center = args.center or (img.shape[1] // 2, img.shape[0] // 2)
    matches = find(img, args.template, args.threshold, args.max, args.roi, args.skip_red,
                   center if args.nearest else None)
    for x, y, score in matches:
        print(f"{x} {y} {score:.3f}")
    sys.exit(0 if matches else 1)


if __name__ == "__main__":
    main()
