"""iPhone 1f farm: the 1F chest until it holds Leather Vest of Ved'miak (farms/1f.want). See
ios/AGENTS.md and farms/1f/AGENTS.md.

    ./ios/run.sh 1f [N] [--slot S]   at most N rounds (default 0: until found),
                                     logging in with save slot S (default 2)

Start and end: the pause menu open. Each round: the shared login, then the ESP32 runs Switch Control
script SCRIPT (walk to the chest, open it and its item info, close it, pause); see ios/one_chest.py.
`touch ios/out/1f.stop` finishes the current round and stops; Ctrl+C stops now.
Log: ios/out/1f.log; screenshot: ios/out/1f_chest.png.
"""
import importlib
import sys

from ios import one_chest

SCRIPT = "a"
ITEM_AT = (7.5, 10.5)  # s after the trigger; measured +8.8..+9.2
want = importlib.import_module("farms.1f").want

if __name__ == "__main__":
    sys.exit(one_chest.main("1f", SCRIPT, want, ITEM_AT))
