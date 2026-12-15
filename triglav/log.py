"""Action log: "HH:MM:SS.mmm [step] what" to stderr and, if set, a log file.

Step numbers match the farm's AGENTS.md, so the log shows exactly what the code does.
"""
import sys
import time
import traceback

from . import files

_file = None
_step = "-"


def set_file(path):
    global _file
    _file = path


def log(msg):
    t = time.time()
    line = f"{time.strftime('%H:%M:%S', time.localtime(t))}.{int(t % 1 * 1000):03d} [{_step}] {msg}"
    print(line, file=sys.stderr)
    if _file:
        files.append(_file, line)


def log_exception():
    log(traceback.format_exc().rstrip())


def safely(fn, *args):
    """Run fn; on an unexpected error log the traceback instead of raising. Returns fn's result
    or None. Interrupts (BaseException) still propagate."""
    try:
        return fn(*args)
    except Exception:
        log_exception()
        return None


def step(n, what):
    global _step
    _step = str(n)
    log(f"== {what}")


def set_step(n):
    global _step
    _step = str(n)
