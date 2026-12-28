#!/usr/bin/env python
"""verify.py — reproducible acceptance harness for the origami-unfold-svg task package.

    python tools/verify.py            # everything + verification-evidence.json
    python tools/verify.py --layout   # required paths only

Pure Python stdlib for folding geometry; Pillow for image diffs; websocket-client + Chromium for
headless-browser checks (CDP: exact 960x540 reference viewport, 390/768/1440 responsive checks).
"""
import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOL = os.path.join(ROOT, "solution")
FRAMES = os.path.join(ROOT, "inputs", "design", "frames")
EVID = os.path.join(ROOT, "evidence")
PORT = 8098
DURATION = 4000
OX, OY, SQ = 320, 110, 320
BASE = (246, 239, 226)
ORDER = ("tl", "tr", "br", "bl")
FLAPS = {
    "tl": {"corner": (0, 0), "a": (160, 0), "b": (0, 160), "mid": (80, 80), "start": 0, "end": 1300},
    "tr": {"corner": (320, 0), "a": (160, 0), "b": (320, 160), "mid": (240, 80), "start": 900, "end": 2200},
    "br": {"corner": (320, 320), "a": (320, 160), "b": (160, 320), "mid": (240, 240), "start": 1800, "end": 3100},
    "bl": {"corner": (0, 320), "a": (0, 160), "b": (160, 320), "mid": (80, 240), "start": 2700, "end": 4000},
}
KEY_TIMES = [0, 650, 1300, 1950, 2600, 3250, 4000]

REQUIRED = [
    "README.md", "LICENSE", "PROVENANCE.md", "rubric.md",
    "task/brief.md", "inputs/design/motion-spec.md", "inputs/tokens.json",
    "inputs/design/poster.png",
    "inputs/design/frames/t_0000.png", "inputs/design/frames/t_0650.png", "inputs/design/frames/t_1300.png",
    "inputs/design/frames/t_1950.png", "inputs/design/frames/t_2600.png", "inputs/design/frames/t_3250.png",
    "inputs/design/frames/t_4000.png",
    "solution/README.md", "solution/index.html", "solution/motion.js", "solution/styles.css",
    "tools/capture_frames.py", "tools/verify.py",
]

results = []


def check(name, ok, detail=""):
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not ok else ""))
    return bool(ok)


# ----------------------------------------------------------------------------- independent geometry
def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def in_out_cubic(x):
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def f2(x):
    return round(x + 1e-9, 2)


def f3(x):
    return round(x + 1e-9, 3)


def expected_state(t):
    t = max(0.0, min(float(DURATION), float(t)))
    flaps = {}
    for k in ORDER:
        sp = FLAPS[k]
        p = in_out_cubic(clamp01((t - sp["start"]) / float(sp["end"] - sp["start"])))
        theta = math.pi * (1 - p)
        cos = math.cos(theta)
        corner = (OX + sp["mid"][0] + cos * (sp["corner"][0] - sp["mid"][0]),
                  OY + sp["mid"][1] + cos * (sp["corner"][1] - sp["mid"][1]))
        a = (OX + sp["a"][0], OY + sp["a"][1])
        b = (OX + sp["b"][0], OY + sp["b"][1])
        shade = 0.68 + 0.32 * abs(cos)
        color = "rgb(%d,%d,%d)" % (round(BASE[0] * shade), round(BASE[1] * shade), round(BASE[2] * shade))
        pts = " ".join("%.2f,%.2f" % (f2(q[0]), f2(q[1])) for q in (corner, a, b))
        flaps[k] = {"p": f3(p), "theta": f3(theta), "cos": f3(cos), "shade": f3(shade),
                    "corner": [f2(corner[0]), f2(corner[1])], "points": pts, "color": color,
                    "creaseOpacity": round(0.15 + 0.75 * p, 3)}
    stage = "阶段 4 · 左下折页展开 / 完成"
    if t < 900:
        stage = "阶段 1 · 左上折页展开"
    elif t < 1800:
        stage = "阶段 2 · 右上折页展开"
    elif t < 2700:
        stage = "阶段 3 · 右下折页展开"
    return {"t": f2(t), "stage": stage, "flaps": flaps}


def expected_hash():
    s = ""
    for t in range(0, DURATION + 1, 100):
        st = expected_state(t)
        for k in ORDER:
            fl = st["flaps"][k]
            s += "%.2f,%.2f,%.3f;" % (fl["corner"][0], fl["corner"][1], fl["shade"])
    h = 0x811c9dc5
    for ch in s.encode("utf-8"):
        h ^= ch
        h = (h * 0x01000193) & 0xffffffff
    return "%08x" % h


def triangle_area(pts_str):
    verts = [tuple(map(float, q.split(","))) for q in pts_str.split()]
    (x1, y1), (x2, y2), (x3, y3) = verts
    return abs((x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)) / 2.0


def parse_points(pts_str):
    return [float(v) for q in pts_str.split() for v in q.split(",")]


def points_equal(actual, expected, tol=0.011):
    a, e = parse_points(actual), parse_points(expected)
    return len(a) == len(e) == 6 and all(abs(x - y) <= tol for x, y in zip(a, e))


# ----------------------------------------------------------------------------- CDP browser
class Browser:
    def __init__(self, keep_open_profile=None):
        self.edge = os.environ.get("VERIFY_BROWSER") or self._find_browser()
        self.port = 9630 + (os.getpid() % 150)
        self.profile = keep_open_profile or tempfile.mkdtemp(prefix="origami_verify_")
        self.proc = subprocess.Popen(
            [self.edge, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
             "--remote-allow-origins=*", f"--remote-debugging-port={self.port}",
             f"--user-data-dir={self.profile}", "--window-size=960,540", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        info = None
        for _ in range(150):
            try:
                info = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=1).read())
                break
            except Exception:
                time.sleep(0.2)
        if not info:
            raise RuntimeError("headless browser did not start: " + self.edge)
        import websocket
        self.ws = websocket.create_connection(info["webSocketDebuggerUrl"], timeout=60)
        self.n = 0
        tg = self._send("Target.createTarget", {"url": "about:blank"})
        self.session = self._send("Target.attachToTarget", {"targetId": tg["targetId"], "flatten": True})["sessionId"]
        self._send("Page.enable", session=self.session)
        self._send("Runtime.enable", session=self.session)

    @staticmethod
    def _find_browser():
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

    def _send(self, method, params=None, session=None):
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        deadline = time.time() + 90
        while time.time() < deadline:
            resp = json.loads(self.ws.recv())
            if resp.get("id") == self.n:
                if "error" in resp:
                    raise RuntimeError(f"{method}: {resp['error']}")
                return resp.get("result", {})
        raise RuntimeError("CDP timeout: " + method)

    def viewport(self, w, h):
        self._send("Emulation.setDeviceMetricsOverride",
                   {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False}, session=self.session)

    def go(self, url, settle=0.15):
        self._send("Page.navigate", {"url": url}, session=self.session)
        time.sleep(settle)
        self.wait_for("document.readyState === 'complete' && !!window.__origami", 8.0)

    def wait_for(self, expr, timeout=6.0):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.ev("(function(){try{return !!(" + expr + ");}catch(e){return false;}})()"):
                    return True
            except Exception:
                pass
            time.sleep(0.08)
        return False

    def ev(self, expr):
        r = self._send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, session=self.session)
        if "exceptionDetails" in r:
            raise RuntimeError("JS error: " + json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300])
        return r["result"].get("value")

    def diag(self):
        ok = self.wait_for("document.getElementById('diag') && document.getElementById('diag').textContent.length > 10", 6.0)
        if not ok:
            raise RuntimeError("diag missing; errors: " + str(self.ev("JSON.stringify(window.__errors||[])")))
        return json.loads(self.ev("document.getElementById('diag').textContent"))

    def shot_bytes(self):
        r = self._send("Page.captureScreenshot", {"format": "png"}, session=self.session)
        return base64.b64decode(r["data"])

    def shot(self, path):
        with open(path, "wb") as f:
            f.write(self.shot_bytes())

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
        shutil.rmtree(self.profile, ignore_errors=True)


def serve(directory, port):
    import http.server
    import socketserver

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=directory, **k)

        def log_message(self, *a):
            pass

        def handle_one_request(self):
            try:
                super().handle_one_request()
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError):
                self.close_connection = True

    class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    httpd = Server(("127.0.0.1", port), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    only_layout = "--layout" in sys.argv
    os.makedirs(EVID, exist_ok=True)
    missing = [p for p in REQUIRED if not os.path.exists(os.path.join(ROOT, p))]
    check("layout: all %d required paths exist" % len(REQUIRED), not missing, missing)
    if only_layout:
        return 0 if not missing else 1

    evid = {"math": {}, "frames": {}, "interactions": {}, "screenshots": {}, "checks": results}
    eh = expected_hash()

    # 1. independent geometry checks
    for t in KEY_TIMES:
        s = expected_state(t)
        ok = all(0 <= s["flaps"][k]["p"] <= 1 and 0.68 <= s["flaps"][k]["shade"] <= 1.000001 for k in ORDER)
        check("math: state at t=%d within bounds" % t, ok, s)
        evid["math"][str(t)] = s
    s0, s4 = expected_state(0), expected_state(4000)
    check("math: t=0 all corners fold to center (480,270)",
          all(s0["flaps"][k]["corner"] == [480.0, 270.0] for k in ORDER), s0)
    check("math: t=4000 all corners reach original square positions",
          all(s4["flaps"][k]["corner"] == [OX + FLAPS[k]["corner"][0], OY + FLAPS[k]["corner"][1]] for k in ORDER), s4)
    check("math: t=4000 shading reaches 1.0 and crease opacity 0.9",
          all(abs(s4["flaps"][k]["shade"] - 1) < 1e-9 and abs(s4["flaps"][k]["creaseOpacity"] - 0.9) < 1e-9 for k in ORDER))
    a0 = sum(triangle_area(s0["flaps"][k]["points"]) for k in ORDER)
    a4 = sum(triangle_area(s4["flaps"][k]["points"]) for k in ORDER)
    check("math: folded/flat flap areas each equal diamond area 51200",
          abs(a0 - 51200) < 1 and abs(a4 - 51200) < 1, (a0, a4))
    check("math: base diamond + 4 flat corner triangles = full square 102400",
          abs(51200 + a4 - SQ * SQ) < 1, 51200 + a4)
    check("math: deterministic hash = " + eh, len(eh) == 8)

    # 2. static: no external refs (xmlns URI is an XML namespace, not a network request)
    ext = []
    for fn in ("index.html", "motion.js", "styles.css"):
        txt = open(os.path.join(SOL, fn), encoding="utf-8").read()
        for m in re.finditer(r"https?://[^\s\"'<>)]+", txt):
            u = m.group(0)
            if u == "http://www.w3.org/2000/svg":
                continue
            ext.append(fn + ":" + u)
    check("static: solution has zero external http(s) references", not ext, ext)

    base = f"http://127.0.0.1:{PORT}/index.html"
    httpd = serve(SOL, PORT)
    br = None
    try:
        br = Browser()
        from PIL import Image, ImageChops, ImageStat

        # 3. keyframe states + pixel comparison
        for t in KEY_TIMES:
            br.viewport(960, 540)
            br.go(f"{base}?clean=1&diag=1&t={t}")
            d = br.diag()
            s = expected_state(t)
            p = "t=%d " % t
            check(p + "no JS errors", d["errors"] == [], d["errors"])
            hosts = [h for h in d["resourceHosts"] if h and h not in ("127.0.0.1", "localhost")]
            check(p + "no external resource hosts", not hosts, hosts)
            check(p + "timecode", d["timecode"] == "%.3fs" % (t / 1000.0), d["timecode"])
            check(p + "clean hides controls", d["clean"] is True)
            check(p + "JS hash matches independent Python hash", d["hash"] == eh, (d["hash"], eh))
            for k in ORDER:
                st = d["state"]["flaps"][k]
                ex = s["flaps"][k]
                for field in ("p", "theta", "cos", "shade"):
                    check(p + "state.%s.%s" % (k, field), abs(float(st[field]) - ex[field]) <= 1e-6, (st[field], ex[field]))
                check(p + "state.%s.corner" % k, st["corner"] == ex["corner"], (st["corner"], ex["corner"]))
                check(p + "DOM flap-%s.points" % k, points_equal(d["flaps"][k], ex["points"]), (d["flaps"][k], ex["points"]))
                check(p + "DOM crease-%s.opacity" % k,
                      abs(float(d["creaseOpacity"][k]) - ex["creaseOpacity"]) <= 0.001, (d["creaseOpacity"][k], ex["creaseOpacity"]))
                check(p + "state.%s.color" % k, st["color"] == ex["color"], (st["color"], ex["color"]))

            shot_bytes = br.shot_bytes()
            with open(os.path.join(EVID, "verify_t%04d.png" % t), "wb") as f:
                f.write(shot_bytes)
            ref = Image.open(os.path.join(FRAMES, "t_%04d.png" % t)).convert("RGB")
            act = Image.open(os.path.join(EVID, "verify_t%04d.png" % t)).convert("RGB")
            same_size = ref.size == act.size == (960, 540)
            diff = ImageChops.difference(ref, act)
            mismatch = sum(diff.convert("L").histogram()[13:])
            sim = 1.0 - mismatch / float(ref.size[0] * ref.size[1])
            evid["frames"]["t%04d" % t] = {"similarity": round(sim, 5), "mismatch_pixels": mismatch, "same_size": same_size}
            check(p + "reference frame size 960x540", same_size, (ref.size, act.size))
            check(p + "pixel similarity >= 0.985", sim >= 0.985, round(sim, 5))

        # 4. determinism
        br.viewport(960, 540)
        br.go(f"{base}?clean=1&t=1950")
        h1 = hashlib.sha256(br.shot_bytes()).hexdigest()
        br.go(f"{base}?clean=1&t=1950")
        h2 = hashlib.sha256(br.shot_bytes()).hexdigest()
        check("determinism: t=1950 renders byte-identical twice", h1 == h2, (h1[:12], h2[:12]))
        evid["determinism"] = {"t1950_sha256_run1": h1, "t1950_sha256_run2": h2, "identical": h1 == h2, "agg_hash": eh}

        # 5. interactions
        inter = {}
        br.go(base)
        check("interaction: initial t is 0 and paused", br.ev("window.__origami.getT()") == 0 and br.ev("window.__origami.isPlaying()") is False)
        br.ev("document.getElementById('btn-play').click()")
        time.sleep(0.7)
        t_fast = br.ev("window.__origami.getT()")
        br.ev("document.getElementById('btn-play').click()")
        tp1 = br.ev("window.__origami.getT()")
        time.sleep(0.35)
        tp2 = br.ev("window.__origami.getT()")
        inter["play_pause"] = {"t_after_0.7s_play": t_fast, "t_pause1": tp1, "t_pause2": tp2,
                               "ok": 180 <= t_fast <= 950 and tp1 == tp2}
        check("interaction: play advances t in real time; pause freezes it", inter["play_pause"]["ok"], inter["play_pause"])

        br.ev("document.querySelector('#hud .speed[data-speed=\"0.25\"]').click()")
        sp = br.ev("window.__origami.getSpeed()")
        br.ev("window.__origami.setT(0)")
        br.ev("document.getElementById('btn-play').click()")
        time.sleep(0.8)
        t_slow = br.ev("window.__origami.getT()")
        br.ev("window.__origami.pause()")
        inter["speed_025"] = {"speed": sp, "t_after_0.8s": t_slow, "t_fast_ref": t_fast,
                              "ok": abs(sp - 0.25) < 1e-9 and 40 <= t_slow <= 0.6 * t_fast + 20}
        check("interaction: 0.25x speed advances ~4x slower", inter["speed_025"]["ok"], inter["speed_025"])
        br.ev("document.querySelector('#hud .speed[data-speed=\"1\"]').click()")
        check("interaction: back to 1x", br.ev("window.__origami.getSpeed()") == 1)

        br.ev("(function(){var s=document.getElementById('scrub'); s.value='1830'; s.dispatchEvent(new Event('input',{bubbles:true}));})()")
        tc = br.ev("document.getElementById('timecode').textContent")
        cur = br.ev("({t:window.__origami.getT(), tl:document.getElementById('flap-tl').getAttribute('points')})")
        ok_scrub = tc == "1.830s" and abs(cur["t"] - 1830) < 1e-9 and points_equal(cur["tl"], expected_state(1830)["flaps"]["tl"]["points"])
        inter["scrub"] = {"timecode": tc, "t": cur["t"], "tl": cur["tl"], "ok": ok_scrub}
        check("interaction: scrubber jumps to 1830 ms and updates SVG geometry", ok_scrub, inter["scrub"])

        br.ev("document.getElementById('btn-replay').click()")
        time.sleep(0.15)
        t_rep = br.ev("window.__origami.getT()")
        br.ev("window.__origami.pause()")
        check("interaction: replay restarts from 0", 0 <= t_rep < 400, t_rep)

        br.ev("window.__origami.setT(0)")
        br.ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:' ',code:'Space',bubbles:true}))")
        time.sleep(0.1)
        k1 = br.ev("window.__origami.isPlaying()")
        br.ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:' ',code:'Space',bubbles:true}))")
        time.sleep(0.05)
        k2 = br.ev("window.__origami.isPlaying()")
        check("interaction: Space toggles play/pause", k1 is True and k2 is False, (k1, k2))
        t_before = br.ev("window.__origami.getT()")
        br.ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',code:'ArrowRight',bubbles:true}))")
        t_after = br.ev("window.__origami.getT()")
        check("interaction: ArrowRight steps +100 ms", abs((t_after - t_before) - 100) < 1e-9, (t_before, t_after))

        br.ev("window.__origami.setT(0)")
        br.ev("(function(){window.__fc=0; window.__f0=performance.now(); function c(){window.__fc++; requestAnimationFrame(c);} requestAnimationFrame(c);})()")
        br.ev("document.getElementById('btn-play').click()")
        time.sleep(1.0)
        fc = br.ev("window.__fc"); el = br.ev("performance.now() - window.__f0")
        br.ev("window.__origami.pause()")
        fps = fc / (el / 1000.0)
        inter["fps"] = {"frames": fc, "elapsed_ms": round(el, 1), "fps": round(fps, 1)}
        check("interaction: animation runs at >= 30 fps (headless, software render)", fps >= 30, round(fps, 1))
        evid["interactions"] = inter

        # 6. responsive screenshots
        for w, h, name in ((390, 844, "shot_390.png"), (768, 900, "shot_768.png"), (1440, 900, "shot_1440.png")):
            br.viewport(w, h)
            br.go(base + "?t=4000")
            sw = br.ev("document.documentElement.scrollWidth")
            iw = br.ev("window.innerWidth")
            br.shot(os.path.join(EVID, name))
            im = Image.open(os.path.join(EVID, name)).convert("L")
            stt = ImageStat.Stat(im)
            blank = stt.stddev[0] < 6
            evid["screenshots"][name] = {"width": im.size[0], "height": im.size[1], "scrollWidth": sw, "innerWidth": iw,
                                         "gray_stddev": round(stt.stddev[0], 2), "rendered": not blank}
            check("viewport %dx%d: no horizontal overflow" % (w, h), sw <= iw, (sw, iw))
            check("viewport %dx%d: screenshot rendered (not blank)" % (w, h), (not blank) and im.size == (w, h),
                  (im.size, round(stt.stddev[0], 2)))
    finally:
        if br:
            br.close()
        httpd.shutdown()

    n_ok = sum(1 for r in results if r["ok"])
    evid["checks"] = results
    evid["summary"] = {"total": len(results), "passed": n_ok, "failed": len(results) - n_ok, "all_passed": n_ok == len(results)}
    evid["environment"] = {"python": sys.version.split()[0], "browser": getattr(br, "edge", "n/a") if br else "n/a",
                           "key_times_ms": KEY_TIMES, "viewport_reference": "960x540 deviceScaleFactor=1"}
    with open(os.path.join(ROOT, "verification-evidence.json"), "w", encoding="utf-8") as f:
        json.dump(evid, f, ensure_ascii=False, indent=1)
    print("-" * 60)
    print(("ALL CHECKS PASSED (%d/%d)" if n_ok == len(results) else "FAILED (%d/%d passed)") % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
