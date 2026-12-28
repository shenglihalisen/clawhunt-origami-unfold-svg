#!/usr/bin/env python
"""Capture the 7 reference keyframes (960x540 PNG) from solution/ at fixed times.

    python tools/capture_frames.py

Writes inputs/design/frames/t_0000.png ... t_4000.png (and inputs/design/poster.png = t_4000).
Requires: websocket-client + a Chromium-based browser (VERIFY_BROWSER to override the path).
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOL = os.path.join(ROOT, "solution")
OUT = os.path.join(ROOT, "inputs", "design", "frames")
KEY_TIMES = [0, 650, 1300, 1950, 2600, 3250, 4000]
PORT = 8096


def find_browser():
    cands = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    for n in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        p = shutil.which(n)
        if p:
            return p
    raise RuntimeError("no Chromium-based browser found; set VERIFY_BROWSER")


class Browser:
    def __init__(self):
        self.edge = os.environ.get("VERIFY_BROWSER") or find_browser()
        self.port = 9611
        self.proc = subprocess.Popen(
            [self.edge, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
             "--remote-allow-origins=*", f"--remote-debugging-port={self.port}",
             f"--user-data-dir={tempfile.mkdtemp(prefix='origami_frames_')}", "--window-size=960,540", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        info = None
        for _ in range(150):
            try:
                info = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=1).read())
                break
            except Exception:
                time.sleep(0.2)
        if not info:
            raise RuntimeError("browser did not start")
        import websocket
        self.ws = websocket.create_connection(info["webSocketDebuggerUrl"], timeout=60)
        self.n = 0
        t = self._send("Target.createTarget", {"url": "about:blank"})
        self.session = self._send("Target.attachToTarget", {"targetId": t["targetId"], "flatten": True})["sessionId"]
        self._send("Page.enable", session=self.session)
        self._send("Runtime.enable", session=self.session)
        self._send("Emulation.setDeviceMetricsOverride",
                   {"width": 960, "height": 540, "deviceScaleFactor": 1, "mobile": False}, session=self.session)

    def _send(self, method, params=None, session=None):
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        deadline = time.time() + 60
        while time.time() < deadline:
            resp = json.loads(self.ws.recv())
            if resp.get("id") == self.n:
                if "error" in resp:
                    raise RuntimeError(f"{method}: {resp['error']}")
                return resp.get("result", {})
        raise RuntimeError("CDP timeout: " + method)

    def go(self, url):
        self._send("Page.navigate", {"url": url}, session=self.session)
        for _ in range(80):
            try:
                r = self._send("Runtime.evaluate", {"expression": "document.readyState === 'complete' && !!window.__origami", "returnByValue": True}, session=self.session)
                if r.get("result", {}).get("value"):
                    break
            except Exception:
                pass
            time.sleep(0.1)
        time.sleep(0.15)

    def shot(self, path):
        r = self._send("Page.captureScreenshot", {"format": "png"}, session=self.session)
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        except Exception:
            pass


def serve(directory, port):
    import http.server
    import socketserver

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=directory, **k)

        def log_message(self, *a):
            pass

    class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    httpd = Server(("127.0.0.1", port), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    os.makedirs(OUT, exist_ok=True)
    httpd = serve(SOL, PORT)
    br = Browser()
    try:
        for t in KEY_TIMES:
            br.go(f"http://127.0.0.1:{PORT}/index.html?clean=1&t={t}")
            out = os.path.join(OUT, "t_%04d.png" % t)
            br.shot(out)
            print("wrote", os.path.relpath(out, ROOT), os.path.getsize(out), "bytes")
        shutil.copyfile(os.path.join(OUT, "t_4000.png"), os.path.join(ROOT, "inputs", "design", "poster.png"))
        print("wrote inputs/design/poster.png")
    finally:
        br.close()
        httpd.shutdown()


if __name__ == "__main__":
    main()
