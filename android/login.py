"""Log in again on the Android device (triglav.login with the device's taps), from the game running.

    sh android/bin/tg android.login [SLOT]     SLOT 1 if not given
"""
import sys

from triglav import login

from .device import tap

if __name__ == "__main__":
    login.relogin(tap, int(sys.argv[1]) if len(sys.argv) > 1 else 1)
