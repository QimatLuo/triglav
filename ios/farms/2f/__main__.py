"""iPhone 2f farm: the 2F chest until it holds Bearded Axe of Ved'miak (farms/2f.want). See
ios/AGENTS.md and farms/2f/AGENTS.md.

    ./ios/run.sh 2f [N] [--slot S]   at most N rounds (default 0: until found),
                                     logging in with save slot S (default 2)

Start and end: the pause menu open. Each round: the shared login, then the ESP32 runs Switch Control
script SCRIPT (walk to the 2F chest, open it and its item info, close it, pause); see
ios/one_chest.py. `touch ios/out/2f.stop` finishes the current round and stops; Ctrl+C stops now.
Log: ios/out/2f.log; screenshot: ios/out/2f_chest.png.
"""
import importlib
import sys

from ios import one_chest

SCRIPT = "a"
ITEM_AT = (8.0, 10.5)  # s after the trigger; measured +9.23 (bubble +8.97, paused +10.0)
want = importlib.import_module("farms.2f").want

if __name__ == "__main__":
    sys.exit(one_chest.main("2f", SCRIPT, want, ITEM_AT))
