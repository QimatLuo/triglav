"""Log in again on the iPhone: triglav.login (the same fixed taps and waits as on Android) with the
iPhone's taps (ios.device.tap_ui), from the game running.

    ./ios/run.sh ios.login [SLOT]     SLOT 1 if not given
"""
import sys

from triglav import login

from .device import tap_ui

if __name__ == "__main__":
    login.relogin(tap_ui, int(sys.argv[1]) if len(sys.argv) > 1 else 1)
