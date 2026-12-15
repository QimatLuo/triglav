"""Screen analysis: functions take a BGR screenshot (720x1920) and return what they found.

Every module also has a CLI for testing: `sh android/bin/tg triglav.vision.<module> [--image F]`
analyses a fresh screenshot (or F) and prints the result.
"""
import argparse
import subprocess

import cv2


def cli(description=""):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--image", help="analyse this PNG instead of a fresh screenshot")
    return ap


def image(args):
    if args.image:
        img = cv2.imread(args.image, cv2.IMREAD_COLOR)
        if img is None:
            raise SystemExit(f"cannot read {args.image}")
        return img
    from android.device import screenshot
    return screenshot()


def ocr(bin_img, psm, whitelist=None):
    """tesseract on a binarized image (dark text on white). Always crop to an ROI first: big
    noisy areas have made tesseract hang."""
    cmd = ["tesseract", "stdin", "stdout", "--psm", str(psm)]
    if whitelist:
        cmd += ["-c", f"tessedit_char_whitelist={whitelist}"]
    ok, png = cv2.imencode(".png", bin_img)
    out = subprocess.run(cmd, input=png.tobytes(), capture_output=True, timeout=30)
    return out.stdout.decode(errors="replace").strip()
