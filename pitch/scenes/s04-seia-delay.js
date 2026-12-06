/* Scene: many actors, one expediente (hub diagram in the Oneleet style). Six actor cards sit
   around the expediente card; dashed spokes run BEHIND the cards, so no line crosses a label.
   Documents travel actor -> expediente -> actor along the spokes, step by step, while a "next
   steps" list (01..05, done / now / pending) advances and a day counter runs to the real average
   of an EIA (T2). The rounds are a scheme, said on the slide. Then two facts: time waiting for the
   titular (T8) and observations discarded as improper (T10). One pause per step: the presenter sets the pace. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-delay"], C = N.copy_es;
  var CX = 600, CY = 600, RX = 400, RY = 300, K = 1.15, LEN = 26000 * K;
  var ACT = [ // id, icon, angle (deg, 0 = right, clockwise), colour
    ["titular", "company", 210, "blue"], ["sea", "sea", 270, "blue"], ["services", "services", 330, "green"],
    ["people", "people", 30, "yellow"], ["ministers", "ministers", 90, "red"], ["court", "court", 150, "red"],
  ];
  /* [from, to, start ms, travel ms, kind, copies]: every move goes through the expediente */
  var MOVES = [
    ["titular", "sea", 1200, 1600, "doc", 1], ["sea", "services", 2800, 1500, "doc", 3], ["sea", "people", 3300, 1500, "doc", 2],
    ["services", "sea", 8000, 1500, "obs", 4], ["people", "sea", 8400, 1500, "obs", 3], ["sea", "titular", 10200, 1500, "obs", 5],
    ["titular", "sea", 12200, 1500, "doc", 1], ["sea", "services", 13900, 1300, "doc", 3], ["services", "sea", 15300, 1200, "obs", 3],
    ["sea", "titular", 16100, 900, "obs", 3],
    ["titular", "ministers", 17600, 1700, "doc", 1], ["people", "court", 18300, 1700, "obs", 2],
  ];
  var STEP_AT = [400, 2600, 7800, 11900, 17400].map(function (t) { return t * K; }), FACTS_AT = 19600 * K;
  /* One pause before each new step and one before the facts: the presenter explains each step. */
  var BEATS = STEP_AT.slice(1).concat([FACTS_AT]).map(function (t) { return t - 60; });
  /* The first pause comes once the cards are up, before the titular sends its study: the
     presenter first says why the expediente goes back and forth. */
  var FIRST_AT = 1300;

  function pos(id) {
    var a = ACT.filter(function (x) { return x[0] === id; })[0], r = (a[2] * Math.PI) / 180;
    return [CX + RX * Math.cos(r), CY + RY * Math.sin(r)];
  }

  Pitch.scene({
    id: "seia-delay",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "paso1", label: "El titular ingresa su estudio", atMs: FIRST_AT }].concat(["Consulta a servicios y ciudadanía", "Observaciones", "Adenda y otra ronda", "Comité y tribunales", "Los datos"].map(function (l, i) { return { id: "paso" + (i + 2), label: l, atMs: BEATS[i] }; })),
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      U.el("span", { class: "tag", text: C.scheme_es, style: "left:1150px;top:78px" }, root);
      var svg = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0" }, root);
      var spokes = ACT.map(function (a) {
        var p = pos(a[0]);
        return U.svg("line", { x1: CX, y1: CY, x2: p[0], y2: p[1], stroke: "var(--c-dash)", "stroke-width": 3, "stroke-dasharray": "8 10", opacity: 0 }, svg);
      });
      var center = U.el("div", { class: "node hub", style: "left:" + (CX - 120) + "px;top:" + (CY - 75) + "px;opacity:0" }, root);
      Pitch.icon(center, "doc", "blue");
      U.el("b", { text: C.center_es }, center);
      var actors = ACT.map(function (a, i) {
        var p = pos(a[0]);
        var n = U.el("div", { class: "node who", style: "left:" + (p[0] - 135) + "px;top:" + (p[1] - 84) + "px;opacity:0" }, root);
        Pitch.icon(n, a[1], a[3]);
        U.el("span", { text: C.actors_es[i] }, n);
        if (C.actors_desc_es) U.el("em", { text: C.actors_desc_es[i] }, n);
        return n;
      });
      var layer = U.el("div", { class: "tokens" }, root);
      var toks = [];
      MOVES.forEach(function (m) {
        for (var k = 0; k < m[5]; k++) toks.push({ m: m, k: k, el: U.el("i", { class: "tok " + m[4], style: "opacity:0" }, layer) });
      });

      var list = U.el("div", { class: "card nexts" }, root);
      var lh = U.el("div", { class: "nexts-h" }, list);
      U.el("b", { text: C.steps_title_es }, lh);
      var done = U.el("span", {}, lh);
      var rows = C.steps_es.map(function (t, i) {
        var r = U.el("div", { class: "nx" }, list);
        U.el("code", { text: (i < 9 ? "0" : "") + (i + 1) }, r);
        U.el("i", {}, r);
        U.el("span", { text: t }, r);
        U.el("em", { text: C.now_es }, r);
        return r;
      });
      var clock = U.el("div", { class: "card hub-clock", style: "opacity:0" }, root);
      Pitch.icon(clock, "clock", "red");
      var days = U.el("div", { class: "big red", text: "0" }, clock);
      U.el("div", { class: "note", style: "position:static", text: C.days_es }, clock);
      var real = Pitch.fig("T2").value, obs = Pitch.fig("T10");
      var facts = [[C.wait_big_es, C.wait_es, "blue"], [U.int(obs.value), C.obs_es, "red"]].map(function (f, i) {
        var c = U.el("div", { class: "card hub-fact", style: "left:" + (1150 + i * 340) + "px;opacity:0" }, root);
        U.el("div", { class: "big " + f[2], text: f[0] }, c);
        U.el("div", { class: "note", style: "position:static", text: f[1] }, c);
        return c;
      });

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; center.style.opacity = e; spokes.forEach(function (s) { s.setAttribute("opacity", e); }); });
      actors.forEach(function (n, i) { tl.at(100 + i * 120, 500, function (e) { n.style.opacity = e; n.style.transform = "scale(" + U.lerp(0.9, 1, e) + ")"; }, { ease: "backOut" }); });
      tl.at(0, LEN, function (e, u) {
        var t = u * LEN, cur = -1;
        STEP_AT.forEach(function (s, i) { if (t >= s) cur = i; });
        rows.forEach(function (r, i) { r.className = "nx " + (i < cur ? "done" : i === cur ? "now" : ""); });
        done.textContent = C.done_es.replace("{n}", Math.max(0, cur)).replace("{m}", rows.length);
      });
      toks.forEach(function (t) {
        var a = pos(t.m[0]), b = pos(t.m[1]), delay = t.k * 110, off = (t.k - (t.m[5] - 1) / 2) * 22;
        tl.at((t.m[2] + delay) * K, t.m[3] * K, function (e) {
          var p = e < 0.5 ? [U.lerp(a[0], CX, e * 2), U.lerp(a[1], CY, e * 2)] : [U.lerp(CX, b[0], e * 2 - 1), U.lerp(CY, b[1], e * 2 - 1)];
          t.el.style.opacity = e > 0.04 && e < 0.96 ? 1 : 0;
          t.el.style.transform = "translate(" + (p[0] - 14 + off) + "px," + (p[1] - 16) + "px)";
        }, { ease: "linear" });
      });
      tl.at(1380, 18500 * K, function (e) { days.textContent = U.int(real * e); clock.style.opacity = U.sub(e, 0, 0.03); }, { ease: "linear" });
      facts.forEach(function (f, i) {
        tl.at(FACTS_AT + i * 1000, 700, function (e) { f.style.opacity = e; f.style.transform = "translateY(" + (1 - e) * 20 + "px)"; }, { ease: "cubicOut" });
      });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
