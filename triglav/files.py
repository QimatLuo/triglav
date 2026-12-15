"""Files written by the scripts (logs, pid/stop files, screenshots).

The scripts run as root, but the deploy dir lives in Termux's home; every file created here is
handed to the Termux user so it stays readable from the Termux app.
"""
import os
import time

TERMUX_HOME = "/data/data/com.termux/files/home"


def own(path):
    # Not root, or not on the Android device (the iOS farms run as root in a container).
    if os.getuid() != 0 or not os.path.isdir(TERMUX_HOME):
        return
    st = os.stat(TERMUX_HOME)
    try:
        os.chown(path, st.st_uid, st.st_gid)
    except OSError:
        pass


def append(path, line):
    new = not os.path.exists(path)
    with open(path, "a") as f:
        f.write(line + "\n")
    if new:
        own(path)


def write(path, data):
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)
    own(path)


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def items_log(text):
    """Append a dated line to items.log (what was looted or sold)."""
    append("items.log", f"{time.strftime('%F %T')} {text}")
