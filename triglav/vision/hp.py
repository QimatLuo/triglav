"""HP in percent, from the red HP bar.

The bar is the red strip right above the 12-slot inventory, below the heart and lightning
buttons: y 1226-1238 (720x1522) across the whole width, full = red (BGR 34, 68, 204) everywhere. The share
of red pixels in its middle row is the HP. A full bar measures 99% (a few edge pixels are not red).

CLI: sh android/bin/tg triglav.vision.hp [--min PCT] [--image F]   prints "hp N%"; exit 0 if >= PCT (98).
"""
import sys

from . import cli, image

ROW = 1232


def hp(img):
    b, g, r = (img[ROW, :, i].astype(int) for i in range(3))
    return int(100 * ((r > 170) & (g < 110) & (b < 80)).mean())


def main():
    ap = cli()
    ap.add_argument("--min", type=int, default=98)
    args = ap.parse_args()
    pct = hp(image(args))
    print(f"hp {pct}%")
    sys.exit(0 if pct >= args.min else 1)


if __name__ == "__main__":
    main()
