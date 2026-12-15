"""Long-running loop helpers: pid file, stop file and interrupt signals.

HUP/INT/TERM raise Interrupted wherever the loop is (a running `input` command is killed by
subprocess on the way out), so the farm can clean up (e.g. reload) right away. `kill PID` is
enough to interrupt a background run.
"""
import os
import signal
from contextlib import contextmanager

from . import files

SIGNALS = (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)


class Interrupted(BaseException):
    """BaseException so that `except Exception` (e.g. log.safely) never swallows an interrupt."""


def _raise(signum, frame):
    raise Interrupted(signal.Signals(signum).name)


def catch_signals():
    for s in SIGNALS:
        signal.signal(s, _raise)


def ignore_signals():
    """While cleaning up after an interrupt, further signals must not cut the cleanup short."""
    for s in SIGNALS:
        signal.signal(s, signal.SIG_IGN)


@contextmanager
def pidfile(path):
    """Keep our PID in path while running. On exit only our own PID is removed (a restarted
    loop may have replaced it already)."""
    pid = str(os.getpid())
    files.write(path, pid + "\n")
    try:
        yield
    finally:
        if (files.read(path) or "").strip() == pid:
            files.remove(path)


def stop_requested(path):
    """True (and the file removed) if path exists: finish the current round, then stop."""
    if os.path.exists(path):
        files.remove(path)
        return True
    return False
