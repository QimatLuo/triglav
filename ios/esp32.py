"""ESP32 Bluetooth input: it runs a Switch Control script recorded on the iPhone (the touches that WDA
cannot replay, see AGENTS.md). Stdlib only.

    python3 -m ios.esp32 SCRIPT      run the script once (e.g. a = 1F: walk to the chest, open it, pause)

The request returns right away ("sent SCRIPT"); the script then plays on the iPhone.
URL: $ESP32_URL. Basic auth "user:password": $ESP32_AUTH, else the file ios/esp32.auth (not in git).
"""
import base64
import os
import sys
import urllib.request

URL = os.getenv("ESP32_URL", "http://192.168.1.125/api/cmd")
AUTH_FILE = os.path.join(os.path.dirname(__file__), "esp32.auth")


def _auth():
    a = os.getenv("ESP32_AUTH")
    if not a and os.path.exists(AUTH_FILE):
        with open(AUTH_FILE) as f:
            a = f.read().strip()
    if not a:
        raise RuntimeError(f"ESP32 auth missing: set ESP32_AUTH=user:password or write it to {AUTH_FILE}")
    return base64.b64encode(a.encode()).decode()


def once(script):
    req = urllib.request.Request(URL, data=f"once {script}".encode(),
                                 headers={"Authorization": "Basic " + _auth()})
    with urllib.request.urlopen(req, timeout=10) as r:
        reply = r.read().decode().strip()
    if reply != f"sent {script}":
        raise RuntimeError(f"ESP32: unexpected reply {reply!r}")
    return reply


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(once(sys.argv[1]))
