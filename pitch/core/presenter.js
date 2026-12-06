/* Presenter panel (key P): Spanish notes for the current beat, next title, timer, elapsed
   time per slide against its slot. `?presenter=1` in a second window shows only the panel and
   follows the main window through BroadcastChannel (works over http, not on file://). */
(function () {
  "use strict";
  var U = Pitch.util;
  var panel, startedAt = 0, entered = {}, last = null, ch = null, only = Pitch.query.get("presenter") === "1";
  var refs = {};

  try { ch = new BroadcastChannel("pitch-hif105"); } catch (e) { ch = null; }

  function fmtTime(ms) {
    var s = Math.max(0, Math.round(ms / 1000));
    return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2);
  }

  function build() {
    panel = U.el("aside", { id: "presenter", "data-ui": "" }, document.body);
    refs.title = U.el("h2", {}, panel);
    refs.notes = U.el("p", { class: "notes" }, panel);
    refs.next = U.el("div", { class: "next" }, panel);
    refs.clock = U.el("div", { class: "clock" }, panel);
    refs.rows = U.el("ol", {}, panel);
    Pitch.list().forEach(function (d) {
      var li = U.el("li", {}, refs.rows);
      U.el("span", { text: d.title }, li);
      U.el("b", { text: fmtTime(d.slotMs) }, li);
    });
    if (only) { document.body.classList.add("presenter-only"); panel.style.display = "block"; }
  }

  function render(s) {
    if (!s || !panel) return;
    last = s;
    var list = Pitch.list(), def = list[s.index], nxt = list[s.index + 1];
    var notes = (Pitch.data.notes.scenes[def.id] || {}).notes_es || [""];
    refs.title.textContent = s.index + 1 + ". " + def.title;
    refs.notes.textContent = notes[Math.min(s.beat, notes.length - 1)];
    refs.next.textContent = nxt ? "Siguiente: " + nxt.title : "Última escena";
    if (entered.index !== s.index) entered = { index: s.index, at: Date.now() };
    tick();
  }

  function tick() {
    if (!panel || !last) return;
    var list = Pitch.list();
    var total = list.reduce(function (a, d) { return a + d.slotMs; }, 0);
    var el = startedAt ? Date.now() - startedAt : 0;
    refs.clock.textContent = fmtTime(el) + " / " + fmtTime(total);
    refs.clock.className = "clock " + (el <= total ? "ok" : el <= 180000 ? "warn" : "bad");
    var cum = 0;
    Array.prototype.forEach.call(refs.rows.children, function (li, i) {
      var slot = list[i].slotMs, begin = cum;
      cum += slot;
      var state = i === last.index ? (startedAt && Date.now() - entered.at > slot * 1.15 ? "bad" : startedAt && Date.now() - entered.at > slot ? "warn" : "ok") : "";
      li.className = (i === last.index ? "now " : "") + state;
      li.title = "empieza en " + fmtTime(begin);
    });
  }

  function post(s) { if (ch && !only) ch.postMessage({ type: "state", state: s, startedAt: startedAt }); }

  Pitch.on("ready", function () {
    build();
    if (only) {
      var cmd = function (name) { return function () { ch && ch.postMessage({ type: "cmd", cmd: name }); }; };
      Pitch.next = cmd("next");
      Pitch.prev = cmd("prev");
      Pitch.go = function () {};
    }
    if (Pitch.query.get("auto") === "1") startedAt = Date.now();
    render(Pitch.state());
  });
  Pitch.on("start", function () { if (!startedAt) startedAt = Date.now(); post(Pitch.state()); });
  Pitch.on("scene", function (s) { render(s); post(s); });
  Pitch.on("beat", function (s) { render(s); post(s); });
  Pitch.on("presenter", function () { if (panel && !only) panel.style.display = panel.style.display === "block" ? "none" : "block"; });
  Pitch.on("escape", function () { if (panel && !only) panel.style.display = "none"; });
  Pitch.on("timer-reset", function () { startedAt = Date.now(); entered = { index: last && last.index, at: Date.now() }; tick(); });
  setInterval(tick, 250);

  if (ch) {
    ch.onmessage = function (ev) {
      var m = ev.data;
      if (only && m.type === "state") { startedAt = m.startedAt; render(m.state); }
      else if (!only && m.type === "cmd") { if (m.cmd === "next") Pitch.next(); else Pitch.prev(); }
    };
  }
})();
