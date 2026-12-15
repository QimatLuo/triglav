"""2f farm loop: the 2F chest until it holds Bearded Axe of Ved'miak (TARGET in __init__.py). See
AGENTS.md in this directory.

    sh android/bin/tg 2f [N] [--slot S]   at most N rounds (default 0: until found),
                                  logging in with save slot S (default 1)

Same as farms/1f (triglav/one_chest.py) with the route recorded from the 2F start: walk.ev (to be
recorded, see AGENTS.md). `touch 2f.stop` finishes the current round and stops; `kill $(cat 2f.pid)`
stops now. Log: 2f.log; screenshot: 2f_chest.png.
"""
import os
import sys
from types import SimpleNamespace

from android import macro
from android.device import save_screenshot, screenshot, tap
from triglav import one_chest

from . import want

# Recorded at wm size 720x1522 from the 2F start (right after login): 1 walk, 2 chest,
# 3 loot bubble (item info), 4 close it, 5 pause. Check with `android.macro show` after recording.
ROUTE = "farms/2f/walk.ev"
CHESTS = {3: 0.08}
DEVICE = SimpleNamespace(tap=tap, route=ROUTE, play=macro.play, screenshot=screenshot,
                         save_screenshot=save_screenshot)


def main(dev=DEVICE):
    if not os.path.exists(dev.route):
        print(f"{dev.route} not recorded yet: see farms/2f/AGENTS.md", file=sys.stderr)
        return 2
    return one_chest.main("2f", lambda slot: one_chest.play_round(dev, "2f", slot, want, CHESTS),
                          dev.save_screenshot)


if __name__ == "__main__":
    sys.exit(main())
