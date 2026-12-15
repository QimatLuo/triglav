"""Quit and log in again with fixed taps and waits (no screenshots), on the 720x1522 layout that the
Android device (wm size 720x1522) shares with the iPhone (ios/device.py converts the taps).

    sh android/bin/tg android.login [SLOT]   Android (SLOT 1 if not given)
    ./ios/run.sh ios.login [SLOT]            iPhone

Start: the game running, or the pause menu open (paused=True). End: the character on the save's floor, the event popup
closed. Tapping the heart closes the popup if it came and does nothing if it did not.
Coordinates are Android input coordinates at 720x1522.
"""
import time

from .log import log

PAUSE = (676, 66)
QUIT = (360, 1116)
QUIT_OK = (360, 796)
# Save list with two saves (the list is laid out by the number of saves: both devices have two).
SLOTS = {1: (360, 810), 2: (360, 950)}
# Start on the character screen. (360, 1280) on the same screen is Delete Character: never tap it.
START = (360, 926)
HEART = (45, 1130)
TITLE_WAIT = 4  # s after OK until the save list is up (Android ~3, iPhone ~2.3)
# s after Start until the event popup has settled (Android ~1.8, iPhone ~3.4 plus its slide-in;
# a tap before it settles is lost)
POPUP_WAIT = 4.6
CLOSE_WAIT = 1.0


def pause(seconds, why=""):
    log(f"wait {seconds} s {why}".rstrip())
    time.sleep(seconds)


def relogin(tap, slot=1, paused=False, start=True):
    """tap(x, y, what) taps the device (Android: android.device.tap; iPhone: ios.device.tap_ui).
    paused: the pause menu is already open (no pause tap).
    start=False: stop on the character screen after picking the save (the caller taps Start and
    closes the event popup, e.g. a recorded iPhone script that does it)."""
    if slot not in SLOTS:
        raise ValueError(f"no save slot {slot} (slots: {sorted(SLOTS)})")
    if not paused:
        tap(*PAUSE, "pause"); pause(0.6)
    tap(*QUIT, "Quit"); pause(0.6)
    tap(*QUIT_OK, "OK"); pause(TITLE_WAIT, "(title screen)")
    tap(*SLOTS[slot], f"save slot {slot}"); pause(0.8)
    if not start:
        return
    tap(*START, "Start"); pause(POPUP_WAIT, "(event popup)")
    tap(*HEART, "heart (closes the event popup)")
    # A touch right after the heart is lost while the popup closes (Android: the walk did not move).
    pause(CLOSE_WAIT, "(popup closing)")

