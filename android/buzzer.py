"""Passive buzzer on the 40-pin header: + on pin 40 (GPIO21), - on pin 34 (GND).

A passive buzzer only clicks on a steady level, so the pin is toggled at the frequency (file
buzzer.hz, HZ_MIN-HZ_MAX, default HZ; software PWM: sleep most of each half period, busy-wait the
rest). The volume (0-100, file buzzer.volume, default 100) is the duty cycle: 100 = 50 %
(loudest), 0 = silent. A running tone re-reads both every second.

android/bin/tg turns it off when a farm starts and on when the farm exits (any reason), so nobody has to
watch the screen: a background process (buzzer.pid) sounds until turned off (next farm,
./android/buzzer.sh quiet).

CLI: sh android/bin/tg android.buzzer on|off|test [SECONDS]|volume [0-100]|hz [HZ]
"""
import os
import signal
import subprocess
import sys
import time

from triglav import files, loop

GPIO = 21  # BCM number
CHIP = "pinctrl-rp1"  # the 40-pin header's GPIO chip (sysfs numbers start at its base)
SYS = "/sys/class/gpio"
PID = "buzzer.pid"
VOLUME = "buzzer.volume"
FREQ = "buzzer.hz"
HZ = 1000  # default: all of 1000-4000 Hz are audible; the user picked 1000
HZ_MIN, HZ_MAX = 100, 5000  # 4000 Hz measured exact in software; much higher gets jittery
SPIN = 0.0002  # s before each edge that is busy-waited instead of slept (sleep overshoots)


def _value_path():
    for c in os.listdir(SYS):
        if c.startswith("gpiochip") and open(f"{SYS}/{c}/label").read().strip() == CHIP:
            n = int(open(f"{SYS}/{c}/base").read()) + GPIO
            break
    else:
        raise RuntimeError(f"GPIO chip {CHIP} not found")
    d = f"{SYS}/gpio{n}"
    if not os.path.isdir(d):
        with open(f"{SYS}/export", "w") as f:
            f.write(str(n))
        for _ in range(20):  # the attributes appear a moment after export
            if os.path.exists(f"{d}/direction"):
                break
            time.sleep(0.05)
    with open(f"{d}/direction", "w") as f:
        f.write("low")
    return f"{d}/value"


def _read_int(path, lo, hi, default):
    try:
        return max(lo, min(hi, int((files.read(path) or "").strip())))
    except ValueError:
        return default


def get_volume():
    return _read_int(VOLUME, 0, 100, 100)


def get_hz():
    return _read_int(FREQ, HZ_MIN, HZ_MAX, HZ)


def _until(t):
    left = t - time.perf_counter()
    if left > SPIN:
        time.sleep(left - SPIN)
    while time.perf_counter() < t:
        pass


def _tone(seconds=None):
    """Sound for seconds (None: until interrupted); the pin is left low."""
    fd = os.open(_value_path(), os.O_WRONLY)
    try:
        t = time.perf_counter()
        end = None if seconds is None else t + seconds
        while end is None or t < end:
            duty = get_volume() / 200
            period = 1 / get_hz()
            block = t + 1  # re-read the settings every second
            while t < block and (end is None or t < end):
                if duty:
                    os.pwrite(fd, b"1", 0)
                    _until(t + period * duty)
                    os.pwrite(fd, b"0", 0)
                t += period
                _until(t)
    finally:
        os.pwrite(fd, b"0", 0)
        os.close(fd)


def _running():
    try:
        pid = int((files.read(PID) or "").strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return pid if b"android.buzzer" in f.read() else None
    except (ValueError, OSError):
        return None


def _loop():
    loop.catch_signals()
    with loop.pidfile(PID):
        try:
            _tone()
        except loop.Interrupted:
            pass


def on():
    if _running():
        return
    subprocess.Popen([sys.executable, "-m", "android.buzzer", "loop"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def off():
    pid = _running()
    if pid:
        os.kill(pid, signal.SIGTERM)
        for _ in range(20):
            if not _running():
                break
            time.sleep(0.05)
    with open(_value_path(), "w") as f:
        f.write("0")


def test(seconds=1):
    off()
    _tone(float(seconds))


def volume(n=None):
    if n is not None:
        files.write(VOLUME, f"{max(0, min(100, int(n)))}\n")
    print(get_volume())


def hz(n=None):
    if n is not None:
        files.write(FREQ, f"{max(HZ_MIN, min(HZ_MAX, int(n)))}\n")
    print(get_hz())


def main():
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    actions = {"on": on, "off": off, "test": test, "volume": volume, "hz": hz, "loop": _loop}
    if cmd not in actions:
        print("usage: sh android/bin/tg android.buzzer on|off|test [SECONDS]|volume [0-100]|hz [HZ]",
              file=sys.stderr)
        return 2
    try:
        actions[cmd](*args)
    except Exception as e:
        # The buzzer is optional: never let it break the farm launcher.
        print(f"buzzer {cmd}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
