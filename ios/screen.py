"""Capture and touch the iPhone screen over the Mac host's forwarded usbmuxd (see ios/AGENTS.md).

  python -m ios.screen shot [out.png]   one screenshot (default ios.png)
  python -m ios.screen serve [port]     keep the connection open and serve HTTP (default 8090):
      GET /screen.png                        PNG of the current screen
      GET /tap?x=X&y=Y[&ms=MS]               touch at X,Y and hold MS ms (default 50)
      GET /swipe?x1=..&y1=..&x2=..&y2=..[&ms=MS]   drag over MS ms (default 300)
      GET /path?p=MS,X,Y;MS,X,Y;...          one finger: down at the first point, moved through the
                                             others (MS = time from touching down), up at the last
      GET /state                             {"screen_on": bool, "app": bundle id in front}
      GET /                                  web remote (remote.html): watch, touch, record routes
      GET /rec/start, /rec/stop[?save=NAME]  record the touches sent over HTTP; saved as
                                             ROUTES_DIR/NAME.route, served at /routes/NAME.route
      GET /health
    Nothing touches the screen on its own (no keepalive, no unlocking): unlock the phone before a run.
    Coordinates are screenshot pixels (1170x2532 on the iPhone 13), not WDA points.

Needs USBMUXD_SOCKET_ADDRESS (HOST:PORT of the forwarded usbmuxd); touches also need WDA_RUNNER
(bundle id of the installed WebDriverAgent runner, see ios/wda-mac.md). iOS 17+ only: a no-root
userspace RSD tunnel, the personalized Developer Disk Image (mounted on connect), the DVT screenshot
service and WebDriverAgent started as an XCUITest from here.
"""
import asyncio
import contextlib
import json
import logging
import os
import signal
import struct
import sys
import time
from urllib.parse import parse_qs, urlsplit

from pymobiledevice3 import usbmux
from pymobiledevice3.exceptions import AlreadyMountedError, ConnectionFailedError
from pymobiledevice3.remote.userspace_tunnel import UserspaceRsdTunnel
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.dvt.instruments.screenshot import Screenshot
from pymobiledevice3.services.dvt.testmanaged.xcuitest import TestConfig, XCUITestService
from pymobiledevice3.services.mobile_image_mounter import auto_mount
from pymobiledevice3.services.wda import DEFAULT_WDA_PORT, WdaServiceClient

log = logging.getLogger("ios.screen")

ROUTES_DIR = "/root/routes"  # on the pmd3-home volume; ./ios/pod.sh get NAME copies one into the repo
DARK = 10  # brightest pixel of a screenshot with the display off is 0


class NotFound(Exception):
    pass


class Device:
    """One tunnel shared by the DVT screenshot channel and WebDriverAgent. Everything is opened
    lazily and reopened once when a call fails (phone unplugged or rebooted, tunnel or runner gone)."""

    def __init__(self, runner=None):
        self.runner = runner or os.getenv("WDA_RUNNER")
        self._stack = None
        self._rsd = None
        self._shot = None
        self._wda = None
        self._runner_task = None
        self._scale = None
        self._lock = asyncio.Lock()
        # Screenshots (DVT) and touches (WDA) are separate channels: a screenshot does not wait for
        # a touch that is playing (only for reconnecting, which goes through _lock).
        self._shot_lock = asyncio.Lock()
        self.recording = None  # [(seconds from start, [(ms, x, y), ...])] while recording
        self._rec_t0 = 0

    async def _open(self):
        stack = contextlib.AsyncExitStack()
        try:
            rsd = await stack.enter_async_context(UserspaceRsdTunnel())
            log.info("tunnel up: %s iOS %s", rsd.udid, rsd.product_version)
            # The DDI is gone after every phone reboot; mounting raises when it is already there.
            with contextlib.suppress(AlreadyMountedError):
                await auto_mount(rsd)
            dvt = await stack.enter_async_context(DvtProvider(rsd))
            self._shot = await stack.enter_async_context(Screenshot(dvt))
        except BaseException:
            await stack.aclose()
            raise
        self._stack, self._rsd = stack, rsd

    async def _open_wda(self):
        if not self.runner:
            raise RuntimeError("WDA_RUNNER is not set")
        cfg = await TestConfig.create_for(self._rsd, runner_bundle_id=self.runner)
        task = asyncio.create_task(XCUITestService(self._rsd).run(cfg), name="wda-runner")
        self._runner_task = task
        self._stack.push_async_callback(self._stop_runner, task)
        deadline = time.monotonic() + 30
        while True:
            if task.done():
                task.result()
                raise RuntimeError("WDA runner exited before it became reachable")
            if time.monotonic() > deadline:
                raise TimeoutError("WDA did not become reachable within 30 s")
            device = await usbmux.select_device(self._rsd.udid)
            try:
                (await device.connect(DEFAULT_WDA_PORT)).close()
                break
            except ConnectionFailedError:
                await asyncio.sleep(0.2)
        wda = WdaServiceClient(service_provider=self._rsd, timeout=30)
        await wda.start_session()
        size = await wda.get_window_size(wda.session_id)
        png = await self._shot.get_screenshot()
        self._scale = struct.unpack(">I", png[16:20])[0] / size["width"]
        self._wda = wda
        log.info("WDA ready (%s), window %sx%s points, %g px/point", self.runner, size["width"], size["height"], self._scale)

    @staticmethod
    async def _stop_runner(task):
        task.cancel()
        with contextlib.suppress(BaseException):
            await task

    async def close(self):
        stack = self._stack
        self._stack = self._rsd = self._shot = self._wda = self._runner_task = None
        if stack is not None:
            with contextlib.suppress(Exception):
                await stack.aclose()

    async def _call(self, fn, wda=False):
        async with self._lock:
            for retry in (False, True):
                try:
                    if self._stack is None:
                        await self._open()
                    if wda and (self._wda is None or self._runner_task.done()):
                        self._wda = None
                        await self._open_wda()
                    return await fn()
                except Exception:
                    if retry:
                        raise
                    log.warning("device call failed, reconnecting", exc_info=True)
                    await self.close()

    async def capture(self) -> bytes:
        """PNG bytes of the current screen (portrait 1170x2532 on the iPhone 13, 16-bit RGB)."""
        shot = self._shot
        if shot is not None:
            try:
                async with self._shot_lock:
                    return await shot.get_screenshot()
            except Exception:
                log.warning("screenshot failed, retrying through the connection lock", exc_info=True)
        return await self._call(lambda: self._shot.get_screenshot())

    async def _wda_json(self, method, path, payload=None):
        return (await self._wda._request_json(method, path, payload)).get("value")

    async def screen_on(self):
        from io import BytesIO
        from PIL import Image
        png = await self.capture()
        return Image.open(BytesIO(png)).convert("L").getextrema()[1] > DARK

    async def app(self):
        return ((await self._call(lambda: self._wda_json("GET", "/wda/activeAppInfo"), wda=True)) or {}).get("bundleId")

    async def state(self):
        return {"screen_on": await self.screen_on(), "app": await self.app(),
                "recording": None if self.recording is None else len(self.recording)}

    async def _actions(self, steps):
        s = self._scale
        steps = [dict(a, x=a["x"] / s, y=a["y"] / s) if "x" in a else a for a in steps]
        payload = {"actions": [{"type": "pointer", "id": "finger1", "parameters": {"pointerType": "touch"},
                                "actions": steps}]}
        await self._wda._request_json("POST", f"/session/{self._wda.session_id}/actions", payload)

    async def tap(self, x, y, ms=50):
        """Touch at screenshot pixel (x, y), hold for ms."""
        await self._call(lambda: self._actions([
            {"type": "pointerMove", "duration": 0, "x": x, "y": y},
            {"type": "pointerDown", "button": 0},
            {"type": "pause", "duration": ms},
            {"type": "pointerUp", "button": 0},
        ]), wda=True)

    async def swipe(self, x1, y1, x2, y2, ms=300):
        """Drag from (x1, y1) to (x2, y2) in screenshot pixels over ms."""
        await self._call(lambda: self._actions([
            {"type": "pointerMove", "duration": 0, "x": x1, "y": y1},
            {"type": "pointerDown", "button": 0},
            {"type": "pointerMove", "duration": ms, "x": x2, "y": y2},
            {"type": "pointerUp", "button": 0},
        ]), wda=True)

    async def path(self, points):
        """One finger along [(ms from touch down, x, y), ...] in screenshot pixels."""
        (t0, x0, y0), steps, prev = points[0], [], points[0][0]
        steps += [{"type": "pointerMove", "duration": 0, "x": x0, "y": y0}, {"type": "pointerDown", "button": 0}]
        for t, x, y in points[1:]:
            steps.append({"type": "pointerMove", "duration": max(0, int(t - prev)), "x": x, "y": y})
            prev = t
        steps.append({"type": "pointerUp", "button": 0})
        await self._call(lambda: self._actions(steps), wda=True)


async def _shot(out: str):
    device = Device()
    try:
        data = await device.capture()
    finally:
        await device.close()
    with open(out, "wb") as f:
        f.write(data)
    print(f"{out}: {len(data)} bytes")


async def _serve(port: int):
    device = Device()

    here = os.path.dirname(os.path.abspath(__file__))

    def record(points):
        if device.recording is not None:
            device.recording.append((time.monotonic() - device._rec_t0, points))

    async def route(path, q):
        n = lambda k, d=None: int(q[k][0]) if k in q else d
        if path == "/":
            with open(os.path.join(here, "remote.html"), "rb") as f:
                return f.read(), "text/html; charset=utf-8"
        if path == "/rec/start":
            device.recording, device._rec_t0 = [], time.monotonic()
            log.info("recording started")
            return (json.dumps(await device.state()) + "\n").encode(), "application/json"
        if path == "/rec/stop":
            rec, device.recording = device.recording or [], None
            name = q.get("save", [None])[0]
            if name:
                if not name.replace("-", "").replace("_", "").replace(".", "").isalnum():
                    raise ValueError("bad name")
                os.makedirs(ROUTES_DIR, exist_ok=True)
                with open(os.path.join(ROUTES_DIR, name + ".route"), "w") as f:
                    f.write(f"# triglav iOS route {name}, recorded {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                            "# SECONDS MS,X,Y;...  (SECONDS from the start of the recording to the touch,\n"
                            "# then the finger: MS from touching down, X,Y screenshot pixels; play: python3 -m ios.route)\n")
                    for t, pts in rec:
                        f.write(f"{t:.3f} " + ";".join(f"{a},{b},{c}" for a, b, c in pts) + "\n")
            log.info("recording stopped: %d touches%s", len(rec), f", saved {name}.route" if name else "")
            return (json.dumps(await device.state()) + "\n").encode(), "application/json"
        if path.startswith("/routes/") and path.endswith(".route"):
            name = os.path.basename(path)
            try:
                with open(os.path.join(ROUTES_DIR, name), "rb") as f:
                    return f.read(), "text/plain; charset=utf-8"
            except FileNotFoundError:
                raise NotFound(path)
        if path == "/screen.png":
            return await device.capture(), "image/png"
        if path == "/tap":
            x, y, ms = n("x"), n("y"), n("ms", 50)
            record([(0, x, y), (ms, x, y)])
            await device.tap(x, y, ms)
            return b"ok\n", "text/plain"
        if path == "/swipe":
            x1, y1, x2, y2, ms = n("x1"), n("y1"), n("x2"), n("y2"), n("ms", 300)
            record([(0, x1, y1), (ms, x2, y2)])
            await device.swipe(x1, y1, x2, y2, ms)
            return b"ok\n", "text/plain"
        if path == "/path":
            pts = [tuple(int(v) for v in p.split(",")) for p in q["p"][0].split(";") if p]
            if len(pts) < 2:
                raise ValueError("need at least 2 points")
            record(pts)
            await device.path(pts)
            return b"ok\n", "text/plain"
        if path == "/state":
            return (json.dumps(await device.state()) + "\n").encode(), "application/json"
        if path == "/health":
            return b"ok\n", "text/plain"
        raise NotFound(path)

    async def handle(reader, writer):
        try:
            request = (await reader.readline()).decode("latin-1").split()
            while (await reader.readline()) not in (b"\r\n", b"\n", b""):
                pass
            url = urlsplit(request[1] if len(request) > 1 else "/")
            t = time.monotonic()
            try:
                body, ctype = await route(url.path, parse_qs(url.query))
                status = "200 OK"
                log.info("%s %s %d bytes in %.2fs", url.path, url.query, len(body), time.monotonic() - t)
            except NotFound:
                body, ctype, status = __doc__.encode(), "text/plain", "404 Not Found"
            except (KeyError, TypeError, ValueError) as e:
                body, ctype, status = f"bad parameters: {e}\n".encode(), "text/plain", "400 Bad Request"
            except Exception as e:
                log.exception("%s failed", url.path)
                body, ctype, status = f"{type(e).__name__}: {e}\n".encode(), "text/plain", "503 Service Unavailable"
            writer.write(
                f"HTTP/1.1 {status}\r\nContent-Type: {ctype}\r\nContent-Length: {len(body)}\r\n"
                "Cache-Control: no-store\r\nConnection: close\r\n\r\n".encode() + body
            )
            await writer.drain()
        finally:
            writer.close()

    # PID 1 in the container ignores SIGTERM by default: podman would wait 10 s and SIGKILL.
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    server = await asyncio.start_server(handle, "0.0.0.0", port)
    log.info("serving http://0.0.0.0:%d/", port)
    try:
        async with server:
            await server.serve_forever()
    finally:
        await device.close()


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    cmd = argv[0] if argv else "shot"
    if cmd == "shot":
        asyncio.run(_shot(argv[1] if len(argv) > 1 else "ios.png"))
    elif cmd == "serve":
        with contextlib.suppress(asyncio.CancelledError):
            asyncio.run(_serve(int(argv[1]) if len(argv) > 1 else 8090))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
