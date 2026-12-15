"""Play routes recorded with the web remote (ios/remote.html) through the iOS pod. Stdlib only:
runs on the VM, no container needed.

    python3 -m ios.route show FILE                 list the touches
    python3 -m ios.route play FILE [FIRST [LAST]]  play touches FIRST..LAST (1-based, as in show)

FILE lines: "SECONDS MS,X,Y;MS,X,Y;..." (SECONDS from the start of the recording to the touch; the
finger: MS from touching down, X,Y screenshot pixels). Each touch is sent at its recorded time
(relative to the first one played), so the gaps between touches are kept.
"""
import os
import sys
import time
import urllib.request

POD = os.getenv("IOS_POD", "http://127.0.0.1:8090")


def load(path):
    out = []
    with open(path) as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                t, pts = line.split()
                out.append((float(t), [tuple(int(v) for v in p.split(",")) for p in pts.split(";")]))
    return out


def kind(pts):
    (_, x0, y0), (ms, x1, y1) = pts[0], pts[-1]
    if all((x, y) == (x0, y0) for _, x, y in pts):
        return f"{'tap' if ms < 300 else 'hold'} ({x0}, {y0}) {ms} ms"
    return f"drag ({x0}, {y0}) -> ({x1}, {y1}) {ms} ms, {len(pts)} points"


def show(path):
    for i, (t, pts) in enumerate(load(path), 1):
        print(f"#{i:<3} {t:7.2f} s  {kind(pts)}")


def send(pts):
    q = ";".join(f"{a},{b},{c}" for a, b, c in pts)
    with urllib.request.urlopen(f"{POD}/path?p={q}", timeout=60 + pts[-1][0] / 1000) as r:
        r.read()


def play(path, first=1, last=None):
    touches = load(path)[first - 1:last]
    if not touches:
        return
    t0, start = touches[0][0], time.monotonic()
    for i, (t, pts) in enumerate(touches, first):
        wait = t - t0 - (time.monotonic() - start)
        if wait > 0:
            time.sleep(wait)
        late = time.monotonic() - start - (t - t0)
        print(f"#{i:<3} {kind(pts)}" + (f"  ({late:.2f} s late)" if late > 0.2 else ""), flush=True)
        send(pts)


def main(argv):
    if len(argv) >= 2 and argv[0] == "show":
        show(argv[1])
    elif len(argv) >= 2 and argv[0] == "play":
        play(argv[1], *(int(a) for a in argv[2:4]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
