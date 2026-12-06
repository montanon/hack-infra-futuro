/* Scene controller: mounts scenes, plays them, pauses at beats, runs transitions.
   Right = next beat / next scene, Left = previous beat / scene (see README.md, "Cómo presentar"). */
(function () {
  "use strict";
  var U = Pitch.util;
  var list = [], idx = -1, cur = null, trans = null, auto = false, armed = false, autoTimer = 0;

  function ctxFor(def, root) {
    return { stage: Pitch.stage, root: root, def: def, theme: Pitch.theme, fig: Pitch.fig, util: U, fmt: U, motion: Pitch.motion, shared: Pitch.shared };
  }

  function mount(def) {
    var root = U.el("section", { class: "scene", "data-scene": def.id }, Pitch.stage);
    var inst = def.mount(root, ctxFor(def, root));
    var tl = inst.timeline;
    tl.setBeats((def.beats || []).map(function (b) { return b.atMs; }));
    tl.seek(0);
    var s = { def: def, root: root, inst: inst, tl: tl };
    tl.on("beat", function () { stopped(s); });
    tl.on("end", function () { stopped(s); });
    tl.on("tick", function (t) { Pitch.emit("tick", { index: idx, t: t, scene: s }); });
    return s;
  }

  function destroy(s) {
    if (s.inst.destroy) s.inst.destroy();
    s.tl.destroy();
    s.root.remove();
  }

  function stopped(s) {
    Pitch.emit("beat", state());
    if (auto && s === cur) {
      clearTimeout(autoTimer);
      autoTimer = setTimeout(function () { if (auto && s === cur) next(); }, 700 / Pitch.speed);
    }
  }

  function state() {
    var tl = cur.tl;
    var passed = tl.beats().filter(function (b) { return b <= tl.t + 1; }).length;
    return { index: idx, scene: cur.def.id, beat: passed, t: tl.t, length: tl.length, playing: tl.playing, total: list.length };
  }

  function nextStop(tl) {
    return tl.beats().filter(function (b) { return b > tl.t + 0.5; })[0] || tl.length;
  }

  function runTransition(prev, nxt, name, done) {
    var T = Pitch.transitions[name] || Pitch.transitions.fade;
    var spec = T(prev.root, nxt.root, { prev: prev, next: nxt, def: nxt.def, origin: nxt.def.transition && nxt.def.transition.origin });
    var tl = Pitch.timeline({ lengthMs: spec.lengthMs });
    tl.at(0, spec.lengthMs, spec.apply, { ease: spec.ease || "linear" });
    var t = (trans = { tl: tl, spec: spec, done: done });
    tl.on("end", function () { if (trans === t) finishTransition(); });
    tl.seek(0);
    tl.play();
  }

  function finishTransition() {
    if (!trans) return;
    var t = trans;
    trans = null;
    t.tl.pause();
    t.tl.seek(t.tl.length);
    t.tl.destroy();
    if (t.spec.cleanup) t.spec.cleanup();
    t.done();
  }

  function go(i, o) {
    o = o || {};
    if (i < 0 || i >= list.length) return;
    finishTransition();
    var prev = cur, back = i < idx, def = list[i];
    var nxt = mount(def);
    idx = i;
    cur = nxt;
    if (o.beat === "end") nxt.tl.seek(nxt.tl.length);
    else if (typeof o.beat === "number" && o.beat > 0) nxt.tl.seek(nxt.tl.beats()[o.beat - 1]);
    var started = function () {
      if (prev) destroy(prev);
      if (Pitch.motion.reduced) nxt.tl.seek(nxt.tl.length);
      else if (!o.paused && o.beat === undefined && (armed || idx > 0)) nxt.tl.play();
      Pitch.emit("scene", state());
      Pitch.emit("beat", state());
      if (Pitch.motion.reduced) stopped(nxt);
    };
    var tin = def.transition && def.transition.in;
    var name = back || Pitch.motion.reduced ? "fade" : tin || "fade";
    if (!prev || o.instant) { if (prev) { destroy(prev); prev = null; } started(); }
    else runTransition(prev, nxt, name, started);
    Pitch.emit("scene", state());
  }

  function next() {
    if (!cur) return;
    if (trans) { finishTransition(); return; }
    var tl = cur.tl;
    if (idx === 0 && !armed) { armed = true; Pitch.emit("start"); if (!Pitch.motion.reduced) { tl.play(); return; } }
    if (Pitch.motion.reduced && tl.t < tl.length - 0.5) { tl.seek(nextStop(tl)); stopped(cur); return; }
    if (tl.playing) { var stop = nextStop(tl); tl.pause(); tl.seek(stop); stopped(cur); return; }
    if (tl.t < tl.length - 0.5) { tl.play(); return; }
    if (idx < list.length - 1) go(idx + 1);
  }

  function prev() {
    if (!cur) return;
    if (trans) { finishTransition(); return; }
    var tl = cur.tl;
    var stops = [0].concat(tl.beats()).filter(function (b) { return b < tl.t - 200; });
    if (stops.length) {
      tl.pause();
      tl.seek(stops[stops.length - 1]);
      stopped(cur);
    } else if (idx > 0) go(idx - 1, { beat: "end" });
  }

  function fit() {
    var s = Math.min(window.innerWidth / Pitch.W, window.innerHeight / Pitch.H);
    Pitch.stageScale = s;
    Pitch.stage.style.transform = "translate(-50%, -50%) scale(" + s + ")";
    if (cur && cur.inst.resize) cur.inst.resize();
  }

  Pitch.next = next;
  Pitch.prev = prev;
  Pitch.go = function (i, beat, instant) { go(i, { beat: beat, instant: !!instant, paused: !!instant }); };
  Pitch.state = function () { return cur ? state() : null; };
  Pitch.list = function () { return list; };
  Pitch.current = function () { return cur; };
  Pitch.setAuto = function (v) { auto = v === undefined ? !auto : v; if (auto) stopped(cur); return auto; };
  Pitch.isAuto = function () { return auto; };
  Pitch.destroyCurrent = function () { if (cur) { destroy(cur); cur = null; } };

  Pitch.boot = function () {
    Pitch.stage = document.getElementById("stage");
    list = Pitch.scenes.filter(function (d) { return !d.available || d.available(); });
    list = list.filter(function (d) { return !d.last; }).concat(list.filter(function (d) { return d.last; }));  // `last` scenes (sources) always close the deck
    fit();
    window.addEventListener("resize", fit);
    var q = Pitch.query;
    if (q.get("presenter") === "1") { Pitch.emit("ready", null); return; } // second window: panel only
    if (q.get("auto") === "1") { auto = true; armed = true; }
    var start = 0, m = /^#\/(\d+)(?:\/(\d+))?/.exec(location.hash);
    var byId = list.map(function (d) { return d.id; }).indexOf(q.get("scene"));
    if (byId >= 0) start = byId; else if (m) start = Math.max(0, Math.min(list.length - 1, +m[1] - 1));
    var beat = m && m[2] ? +m[2] : undefined;
    if (q.get("paused") === "1") { go(start, { instant: true, paused: true, beat: beat }); }
    else go(start, { instant: true, beat: beat });
    if (q.get("t")) cur.tl.seek(+q.get("t"));
    Pitch.emit("ready", state());
  };
})();
