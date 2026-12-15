"""Web page on the device (http://192.168.1.200:8080): buzzer controls, screen brightness, farm
logs, start/stop/abort a farm, and a screenshot. Starting a farm here runs the deployed code (no
deploy, unlike ./android/run.sh FARM). Runs as root from the deploy dir (android/bin/tg), so paths are relative to
it, like run.sh's $D. No authentication: anyone on the LAN can use it.

Started in the background by ./android/web.sh (also by ./android/run.sh after deploying, so it runs new code).

CLI: sh android/bin/tg android.web [PORT]
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from triglav import files, loop

from . import buzzer

PORT = 8080
PID = "web.pid"
MAX_LINES = 5000


def farms():
    return sorted(f for f in os.listdir("farms") if os.path.isfile(f"farms/{f}/__main__.py"))


def running():
    """Name of the running farm (same check as run.sh), or None."""
    for f in farms():
        try:
            pid = int(open(f"{f}.pid").read().strip())
            if f"farms.{f}".encode() in open(f"/proc/{pid}/cmdline", "rb").read():
                return f, pid
        except (ValueError, OSError):
            pass
    return None, None


def logs():
    """Farm names with a log, plus items (items.log); most recently written first."""
    names = [f for f in farms() if os.path.exists(f"{f}.log")] + ["items"]
    return sorted(names, key=lambda f: -os.path.getmtime(f"{f}.log") if os.path.exists(f"{f}.log") else 0)


def tail(path, n):
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            block, data = 65536, b""
            while size > 0 and data.count(b"\n") <= n:
                step = min(block, size)
                size -= step
                f.seek(size)
                data = f.read(step) + data
    except OSError:
        return ""
    return b"\n".join(data.splitlines()[-n:]).decode("utf-8", "replace")


BRIGHTNESS_LEVELS = (0, 1, 35)


def brightness(value=None):
    """Screen brightness in percent (like brightness.sh); only BRIGHTNESS_LEVELS can be set."""
    cmd = ["/system/bin/cmd", "display"]
    if value is not None:
        if float(value) not in BRIGHTNESS_LEVELS:
            raise ValueError(f"brightness must be one of {BRIGHTNESS_LEVELS}")
        subprocess.run(cmd + ["set-brightness", str(float(value)), "--unit", "percentage"],
                       capture_output=True, timeout=5)
    out = subprocess.run(cmd + ["get-brightness", "--unit", "percentage"], capture_output=True,
                         text=True, timeout=5).stdout
    try:
        return round(float(out.strip()), 1)
    except ValueError:
        return None


def status():
    farm, _ = running()
    return {"farm": farm, "farms": farms(), "logs": logs(), "buzzing": bool(buzzer._running()),
            "volume": buzzer.get_volume(), "hz": buzzer.get_hz()}


def buzzer_action(action, value):
    if action == "off":
        buzzer.off()
    elif action == "on":
        buzzer.on()
    elif action == "test":
        seconds = max(0.1, min(10.0, float(value or 1)))
        threading.Thread(target=buzzer.test, args=(seconds,), daemon=True).start()
    elif action == "volume":
        files.write(buzzer.VOLUME, f"{max(0, min(100, int(value)))}\n")
    elif action == "hz":
        files.write(buzzer.FREQ, f"{max(buzzer.HZ_MIN, min(buzzer.HZ_MAX, int(value)))}\n")
    else:
        raise ValueError(action)


def start(name):
    """Start a farm in the background like run.sh (without deploying: runs the deployed code)."""
    if name not in farms():
        raise ValueError(f"unknown farm {name!r}")
    subprocess.Popen(["/system/bin/sh", "android/bin/tg", name], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    for _ in range(50):  # until its pid file shows up, so the next status already has it
        if running()[0]:
            break
        time.sleep(0.1)


def farm_action(action, name=None):
    farm, pid = running()
    if action == "start":
        if farm:
            raise ValueError(f"{farm} is already running")
        return start(name)
    if not farm:
        raise ValueError("no farm is running")
    if action == "stop":
        files.write(f"{farm}.stop", "")
    elif action == "abort":
        os.kill(pid, signal.SIGTERM)
    else:
        raise ValueError(action)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[-1] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            self.send(200, PAGE.replace("%LEVELS%", json.dumps(BRIGHTNESS_LEVELS)),
                      "text/html; charset=utf-8")
        elif u.path == "/api/status":
            self.send(200, json.dumps(status()))
        elif u.path == "/api/brightness":
            self.send(200, json.dumps({"brightness": brightness()}))
        elif u.path == "/api/log":
            name = q.get("name", "")
            if name not in logs():
                return self.send(404, "unknown log", "text/plain")
            n = max(1, min(MAX_LINES, int(q.get("n", 200))))
            self.send(200, tail(f"{name}.log", n), "text/plain; charset=utf-8")
        elif u.path == "/screen.png":
            png = subprocess.run(["/system/bin/screencap", "-p"], capture_output=True,
                                 timeout=10).stdout
            self.send(200, png, "image/png")
        else:
            self.send(404, "not found", "text/plain")

    def do_POST(self):
        u = urlparse(self.path)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
            if u.path == "/api/buzzer":
                buzzer_action(body.get("action"), body.get("value"))
            elif u.path == "/api/brightness":
                return self.send(200, json.dumps({"brightness": brightness(body.get("value"))}))
            elif u.path == "/api/farm":
                farm_action(body.get("action"), body.get("name"))
            else:
                return self.send(404, "not found", "text/plain")
        except Exception as e:
            return self.send(400, json.dumps({"error": str(e)}))
        self.send(200, json.dumps(status()))


PAGE = """<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Triglav</title>
<style>
body{font-family:sans-serif;margin:0;background:#111;color:#ddd;height:100vh;display:flex;
  flex-direction:column}
header{padding:8px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:#222}
main{flex:1;display:flex;min-height:0}
#side{display:none;flex-direction:column;gap:4px;max-width:45%;padding:8px;border-left:1px solid #444}
#side img{flex:1;min-height:0;max-width:100%;object-fit:contain;object-position:top;cursor:pointer}
#side small{color:#999}
fieldset{border:1px solid #444;border-radius:6px;padding:4px 8px;display:flex;gap:6px;
  align-items:center;flex-wrap:wrap}
legend{font-size:12px;color:#999}
button,select,input{font-size:15px;background:#333;color:#eee;border:1px solid #555;
  border-radius:4px;padding:4px 8px}
button.big{background:#a22;font-weight:bold}
input[type=number]{width:5em}
button.on{background:#c80;color:#000;font-weight:bold}
#on{color:#f66;font-weight:bold}
pre{flex:1;overflow:auto;margin:0;padding:8px;white-space:pre-wrap;word-break:break-all;font-size:13px}
#err{color:#f66}
</style></head><body>
<header>
<fieldset><legend>蜂鳴器 <span id="on"></span></legend>
  <button class="big" onclick="bz('off')">關閉</button>
  <button onclick="bz('test',1)">測試 1 s</button>
  音量 <input id="vol" type="number" min="0" max="100" onchange="bz('volume',this.value)">
  Hz <input id="hz" type="number" min="100" max="5000" step="100" onchange="bz('hz',this.value)">
</fieldset>
<fieldset><legend>螢幕</legend>
  亮度 <span id="bright"></span>
</fieldset>
<fieldset><legend>刷法</legend>
  <span id="farm"></span>
  <select id="pick"></select>
  <button id="start" onclick="farm('start')">執行</button>
  <button id="stop" onclick="farm('stop')">本輪後停止</button>
  <button id="abort" onclick="farm('abort')">立即中斷</button>
</fieldset>
<fieldset><legend>Log</legend>
  <select id="log" onchange="follow=true;loadLog()"></select>
  行數 <input id="n" type="number" value="200" min="10" max="5000" onchange="loadLog()">
  <label><input id="auto" type="checkbox" checked>自動更新</label>
</fieldset>
<fieldset><legend>畫面</legend><button onclick="shot()">截圖</button></fieldset>
<span id="err"></span>
</header>
<main>
<pre id="out"></pre>
<div id="side"><div><small id="when"></small> <button onclick="$('side').style.display='none'">關閉</button></div>
  <img id="screen" title="點圖片重新截圖" onclick="shot()"></div>
</main>
<script>
let follow = true;
const $ = id => document.getElementById(id);
async function api(path, body) {
  const r = await fetch(path, body ? {method: 'POST', body: JSON.stringify(body)} : {});
  const j = await r.json();
  $('err').textContent = j.error || '';
  if (!j.error) show(j);
  return j;
}
function show(s) {
  $('on').textContent = s.buzzing ? '響著' : '';
  if (document.activeElement !== $('vol')) $('vol').value = s.volume;
  if (document.activeElement !== $('hz')) $('hz').value = s.hz;
  $('farm').textContent = s.farm ? s.farm + ' 執行中' : '沒有刷法在跑';
  $('stop').disabled = $('abort').disabled = !s.farm;
  $('start').disabled = $('pick').disabled = !!s.farm;
  const pick = $('pick');
  if (!pick.options.length) {
    pick.innerHTML = s.farms.map(f => `<option>${f}</option>`).join('');
    pick.value = s.farm || s.logs.find(f => s.farms.includes(f)) || s.farms[0];
  }
  const sel = $('log'), cur = sel.value;
  const names = s.logs.join();
  if (sel.dataset.names !== names) {
    sel.dataset.names = names;
    sel.innerHTML = s.logs.map(f => `<option>${f}</option>`).join('');
    sel.value = cur || s.farm || s.logs[0];
  }
}
const bz = (action, value) => api('/api/buzzer', {action, value});
function farm(action) {
  const name = $('pick').value;
  const msg = {start: `執行 ${name}？`, stop: '本輪結束後停止刷法？', abort: '立即中斷刷法？'}[action];
  if (!confirm(msg)) return;
  if (action === 'start') { $('log').value = name; follow = true; }
  api('/api/farm', {action, name});
}
async function loadLog() {
  const name = $('log').value;
  if (!name) return;
  const out = $('out');
  const atBottom = out.scrollTop + out.clientHeight >= out.scrollHeight - 30;
  const r = await fetch(`/api/log?name=${name}&n=${$('n').value}`);
  out.textContent = await r.text();
  if (follow || atBottom) { out.scrollTop = out.scrollHeight; follow = false; }
}
function shot() {
  $('screen').src = '/screen.png?' + Date.now();
  $('when').textContent = new Date().toLocaleTimeString();
  $('side').style.display = 'flex';
}
async function tick() {
  try { await api('/api/status'); if ($('auto').checked || follow) await loadLog(); }
  catch (e) { $('err').textContent = '連不上裝置'; }
  setTimeout(tick, 2000);
}
const LEVELS = %LEVELS%;
$('bright').innerHTML = LEVELS.map(v =>
  `<button data-v="${v}" onclick="bright({value:${v}})">${v} %</button>`).join(' ');
async function bright(body) {
  const r = await fetch('/api/brightness', body ? {method: 'POST', body: JSON.stringify(body)} : {});
  const j = await r.json();
  $('err').textContent = j.error || '';
  if (j.error) return;
  const b = j.brightness;
  for (const btn of $('bright').children)
    btn.classList.toggle('on', b != null && Math.abs(btn.dataset.v - b) < 0.5);
  $('bright').title = b == null ? '目前亮度未知' : `目前 ${b} %`;
}
bright();
tick();
</script></body></html>
"""


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    loop.catch_signals()
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    server.daemon_threads = True
    with loop.pidfile(PID):
        try:
            server.serve_forever()
        except loop.Interrupted:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
