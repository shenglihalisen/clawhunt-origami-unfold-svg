/* motion.js — single-clock, deterministic 4-stage SVG origami unfolding.
 * Everything on screen is a pure function of time t (ms, 0..4000): stateOf(t) -> apply(t).
 * Playback only advances t; scrubbing / ?t= / speed / pause all go through apply(t).
 */
(function () {
  "use strict";

  var DURATION = 4000;
  var OX = 320, OY = 110, SQ = 320;
  var BASE = [246, 239, 226];
  var ORDER = ["tl", "tr", "br", "bl"];
  var FLAPS = {
    tl: { corner: [0, 0], a: [160, 0], b: [0, 160], mid: [80, 80], start: 0, end: 1300 },
    tr: { corner: [320, 0], a: [160, 0], b: [320, 160], mid: [240, 80], start: 900, end: 2200 },
    br: { corner: [320, 320], a: [320, 160], b: [160, 320], mid: [240, 240], start: 1800, end: 3100 },
    bl: { corner: [0, 320], a: [0, 160], b: [160, 320], mid: [80, 240], start: 2700, end: 4000 }
  };

  window.__errors = [];
  window.addEventListener("error", function (e) { window.__errors.push(String(e.message || e.error || e)); });
  window.addEventListener("unhandledrejection", function (e) { window.__errors.push("unhandledrejection: " + String(e.reason)); });

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function seg(t, a, b) { return clamp01((t - a) / (b - a)); }
  function inOutCubic(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; }
  function pt(p) { return [OX + p[0], OY + p[1]]; }
  function f2(x) { return Math.round(x * 100) / 100; }
  function f3(x) { return Math.round(x * 1000) / 1000; }

  function stateOf(t) {
    t = Math.max(0, Math.min(DURATION, Number(t) || 0));
    var flaps = {};
    for (var i = 0; i < ORDER.length; i++) {
      var k = ORDER[i], spec = FLAPS[k];
      var p = inOutCubic(seg(t, spec.start, spec.end));
      var theta = Math.PI * (1 - p);
      var cos = Math.cos(theta);
      var corner = pt([
        spec.mid[0] + cos * (spec.corner[0] - spec.mid[0]),
        spec.mid[1] + cos * (spec.corner[1] - spec.mid[1])
      ]);
      var a = pt(spec.a), b = pt(spec.b);
      var shade = 0.68 + 0.32 * Math.abs(cos);
      var color = "rgb(" + Math.round(BASE[0] * shade) + "," +
        Math.round(BASE[1] * shade) + "," + Math.round(BASE[2] * shade) + ")";
      flaps[k] = {
        p: f3(p), theta: f3(theta), cos: f3(cos), shade: f3(shade),
        crease: (0.15 + 0.75 * p).toFixed(3),
        corner: [f2(corner[0]), f2(corner[1])],
        a: [f2(a[0]), f2(a[1])], b: [f2(b[0]), f2(b[1])],
        points: [corner, a, b].map(function (q) { return f2(q[0]) + "," + f2(q[1]); }).join(" "),
        color: color
      };
    }
    var stage = "阶段 4 · 左下折页展开 / 完成";
    if (t < 900) stage = "阶段 1 · 左上折页展开";
    else if (t < 1800) stage = "阶段 2 · 右上折页展开";
    else if (t < 2700) stage = "阶段 3 · 右下折页展开";
    return { t: f2(t), stage: stage, flaps: flaps };
  }

  function fnv1a(str) {
    var h = 0x811c9dc5;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return ("00000000" + h.toString(16)).slice(-8);
  }

  function hash() {
    var s = "";
    for (var t = 0; t <= DURATION; t += 100) {
      var st = stateOf(t);
      for (var i = 0; i < ORDER.length; i++) {
        var fl = st.flaps[ORDER[i]];
        s += fl.corner[0].toFixed(2) + "," + fl.corner[1].toFixed(2) + "," + fl.shade.toFixed(3) + ";";
      }
    }
    return fnv1a(s);
  }

  var $ = function (id) { return document.getElementById(id); };
  var el = {};
  function refs() {
    el.play = $("btn-play"); el.replay = $("btn-replay"); el.scrub = $("scrub");
    el.timecode = $("timecode"); el.stage = $("stage"); el.hash = $("hash-readout");
    el.stageWrap = $("stage-wrap"); el.svg = $("scene");
  }

  var H = hash();
  function apply(t) {
    var st = stateOf(t);
    for (var i = 0; i < ORDER.length; i++) {
      var k = ORDER[i], fl = st.flaps[k];
      var poly = $("flap-" + k), crease = $("crease-" + k);
      if (poly) { poly.setAttribute("points", fl.points); poly.setAttribute("fill", fl.color); }
      if (crease) crease.setAttribute("opacity", fl.crease);
    }
    var stageText = $("stage-text");
    if (stageText) stageText.textContent = st.stage;
    el.timecode.textContent = (st.t / 1000).toFixed(3) + "s";
    el.stage.textContent = st.stage;
    el.scrub.value = String(Math.round(st.t));
    el.hash.textContent = "hash " + H;
    return st;
  }

  function fit() {
    var s = el.stageWrap.clientWidth / 960;
    el.svg.style.transform = "scale(" + s + ")";
    el.stageWrap.style.height = Math.round(540 * s) + "px";
    return s;
  }

  var t = 0, playing = false, speed = 1, lastTs = null;
  function setT(v) { t = Math.max(0, Math.min(DURATION, v)); apply(t); }
  function syncPlayBtn() {
    el.play.textContent = playing ? "\u275a\u275a \u6682\u505c" : "\u25b6 \u64ad\u653e";
    el.play.setAttribute("aria-pressed", playing ? "true" : "false");
  }
  function syncSpeeds() {
    var bs = document.querySelectorAll(".hbtn.speed");
    for (var i = 0; i < bs.length; i++) {
      bs[i].setAttribute("aria-pressed", Number(bs[i].getAttribute("data-speed")) === speed ? "true" : "false");
    }
  }
  function tick(ts) {
    if (!playing) return;
    if (lastTs === null) lastTs = ts;
    var dt = ts - lastTs;
    lastTs = ts;
    if (dt > 250) dt = 250;
    t = Math.min(DURATION, t + dt * speed);
    apply(t);
    if (t >= DURATION) { playing = false; lastTs = null; syncPlayBtn(); return; }
    requestAnimationFrame(tick);
  }
  function play() {
    if (playing) return;
    if (t >= DURATION) setT(0);
    playing = true; lastTs = null; syncPlayBtn();
    requestAnimationFrame(tick);
  }
  function pause() { playing = false; lastTs = null; syncPlayBtn(); }
  function toggle() { if (playing) pause(); else play(); }
  function replay() { pause(); setT(0); play(); }
  function setSpeed(v) { speed = v; syncSpeeds(); }

  function writeDiag() {
    var hosts = {};
    try {
      performance.getEntriesByType("resource").forEach(function (r) {
        var h = ""; try { h = new URL(r.name).hostname; } catch (e) { h = "(inline)"; }
        hosts[h] = (hosts[h] || 0) + 1;
      });
    } catch (e) { hosts["(error)"] = 1; }
    var diag = {
      errors: window.__errors, resourceHosts: hosts,
      scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth,
      t: t, timecode: el.timecode.textContent, scrubValue: el.scrub.value,
      playing: playing, speed: speed, clean: document.body.classList.contains("clean"),
      state: stateOf(t), hash: H,
      flaps: {
        tl: $("flap-tl").getAttribute("points"), tr: $("flap-tr").getAttribute("points"),
        br: $("flap-br").getAttribute("points"), bl: $("flap-bl").getAttribute("points")
      },
      creaseOpacity: {
        tl: $("crease-tl").getAttribute("opacity"), tr: $("crease-tr").getAttribute("opacity"),
        br: $("crease-br").getAttribute("opacity"), bl: $("crease-bl").getAttribute("opacity")
      }
    };
    var pre = document.createElement("pre");
    pre.id = "diag"; pre.hidden = true; pre.textContent = JSON.stringify(diag);
    document.body.appendChild(pre);
  }

  function boot() {
    refs();
    var params = new URLSearchParams(location.search);
    if (params.get("clean") === "1") document.body.classList.add("clean");
    fit();
    window.addEventListener("resize", fit);
    var tv = parseFloat(params.get("t"));
    if (params.get("t") !== null && params.get("t") !== "" && isFinite(tv)) {
      t = Math.max(0, Math.min(DURATION, tv));
    } else {
      t = 0;
    }
    apply(t);
    syncPlayBtn(); syncSpeeds();

    el.play.addEventListener("click", toggle);
    el.replay.addEventListener("click", replay);
    el.scrub.addEventListener("input", function () { pause(); setT(Number(el.scrub.value)); });
    var bs = document.querySelectorAll(".hbtn.speed");
    for (var i = 0; i < bs.length; i++) {
      (function (b) { b.addEventListener("click", function () { setSpeed(Number(b.getAttribute("data-speed"))); }); })(bs[i]);
    }
    document.addEventListener("keydown", function (e) {
      if (e.key === " " || e.code === "Space") { e.preventDefault(); toggle(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); pause(); setT(t - 100); }
      else if (e.key === "ArrowRight") { e.preventDefault(); pause(); setT(t + 100); }
      else if (e.key === "r" || e.key === "R") { replay(); }
      else if (e.key === "s" || e.key === "S") { setSpeed(speed < 1 ? 1 : 0.25); }
    });
    if (params.get("diag") === "1") writeDiag();
  }

  window.__origami = {
    duration: DURATION, hash: hash, stateOf: stateOf, apply: apply,
    play: play, pause: pause, toggle: toggle, replay: replay, setSpeed: setSpeed,
    setT: function (v) { pause(); setT(v); return stateOf(t); },
    getT: function () { return t; }, isPlaying: function () { return playing; }, getSpeed: function () { return speed; },
    fit: fit
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
