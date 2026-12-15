"""1f farm loop: hunt for wanted items (triglav/wanted.py) in a chest on 1F. See AGENTS.md in this directory.

    sh android/bin/tg 1f [N] [--slot S]   at most N rounds (default 0: until the wanted item is found),
                                  logging in with save slot S (default 1)

Needs wm size 720x1522 (the layout shared with the iPhone). Start and end: the pause menu open.
Each round logs in again with fixed taps (triglav/login.py), then plays the recorded walk (walk to
the chest, wait there, open it and its item info, close it, pause) without stopping; see
triglav/one_chest.py. The item info is screenshotted in the background at the touch in CHESTS.
`touch 1f.stop` finishes the current round and stops; `kill $(cat 1f.pid)` stops now (any
finger still down is lifted). Log: 1f.log; screenshot: 1f_chest.png.
"""
import sys
from types import SimpleNamespace

from android import macro
from android.device import save_screenshot, screenshot, tap
from triglav import one_chest
from triglav.wanted import wanted

# Recorded at wm size 720x1522 from the 1F start (right after login), the character waiting at the
# chest before it is tapped: 1 walk, 2 chest, 3 loot bubble (item info), 4 close it, 5 pause.
ROUTE = "farms/1f/walk.ev"
# Touch number in ROUTE after which the item info of the chest is open -> delay s after that touch
# is lifted.
CHESTS = {3: 0.08}
# Everything that depends on the device: taps, the route and how it is played, screenshots (in the
# 720x1522 layout). play(route, on_release={touch number: fn}) runs fn after that touch.
DEVICE = SimpleNamespace(tap=tap, route=ROUTE, play=macro.play, screenshot=screenshot,
                         save_screenshot=save_screenshot)


def main(dev=DEVICE):
    return one_chest.main("1f", lambda slot: one_chest.play_round(dev, "1f", slot, wanted, CHESTS),
                          dev.save_screenshot)


if __name__ == "__main__":
    sys.exit(main())
