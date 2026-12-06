/* Scene: many actors, one expediente. Six actors sit around the expediente; documents travel
   between them step by step (filing, consultation, observations, adenda, another round, appeals)
   while a step list on the right lights up and a day counter runs to the real average of an EIA (T2).
   The rounds are a scheme, said on the slide. Then two facts: time waiting for the titular (T8)
   and observations discarded as improper (T10). Three beats so the presenter sets the pace. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-delay"], C = N.copy_es;
  var CX = 700, CY = 590, R = 320, LEN = 26000, BEATS = [7600, 17000];
  var ACT = [ // id, icon, angle (deg, 0 = right, clockwise), colour
    ["titular", "company", 205, "blue"], ["sea", "sea", 270, "blue"], ["services", "services", 335, "green"],
    ["people", "people", 25, "yellow"], ["ministers", "ministers", 90, "red"], ["court", "court", 155, "red"],
  ];
  /* [from, to, start ms, travel ms, kind, copies] */
  var MOVES = [
    ["titular", "sea", 900, 1400, "doc", 1], ["sea", "services", 2700, 1400, "doc", 3], ["sea", "people", 3100, 1400, "doc", 3],
    ["services", "sea", 8000, 1400, "obs", 5], ["people", "sea", 8300, 1400, "obs", 4], ["sea", "titular", 10000, 1400, "obs", 6],
    ["titular", "sea", 12200, 1400, "doc", 1], ["sea", "services", 13800, 1200, "doc", 3], ["services", "sea", 15200, 1200, "obs", 4],
    ["sea", "titular", 16000, 1000, "obs", 4],
    ["titular", "ministers", 17600, 1600, "doc", 1], ["people", "court", 18200, 1600, "obs", 2],
  ];
  var STEP_AT = [400, 2500, 7800, 11800, 17400];

  function pos(id) {
    var a = ACT.filter(function (x) { return x[0] === id; })[0];
    var r = (a[2] * Math.PI) / 180;
    return [CX + R * Math.cos(r), CY + R * Math.sin(r)];
  }

  Pitch.scene({
    id: "seia-delay",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "observaciones", label: "Observaciones y rondas", atMs: BEATS[0] }, { id: "recursos", label: "Comité y tribunales", atMs: BEATS[1] }],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      U.el("span", { class: "tag", text: C.scheme_es, style: "left:1290px;top:78px" }, root);
      var svg = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0" }, root);
      var ring = U.svg("circle", { cx: CX, cy: CY, r: R, fill: "none", stroke: "var(--c-line)", "stroke-width": 3, "stroke-dasharray": "4 12", opacity: 0 }, svg);
      var center = U.el("div", { class: "hub-center", style: "left:" + (CX - 80) + "px;top:" + (CY - 95) + "px;opacity:0" }, root);
      Pitch.icon(center, "doc", "blue");
      U.el("b", { text: C.center_es }, center);
      var actors = ACT.map(function (a, i) {
        var p = pos(a[0]);
        var n = U.el("div", { class: "actor", style: "left:" + (p[0] - 95) + "px;top:" + (p[1] - 70) + "px;opacity:0" }, root);
        Pitch.icon(n, a[1], a[3]);
        U.el("span", { text: C.actors_es[i] }, n);
        return n;
      });
      var layer = U.el("div", { class: "tokens" }, root);
      var toks = [];
      MOVES.forEach(function (m) {
        for (var k = 0; k < m[5]; k++) toks.push({ m: m, k: k, el: U.el("i", { class: "tok " + m[4], style: "opacity:0" }, layer) });
      });

      var side = U.el("div", { class: "steps" }, root);
      var steps = C.steps_es.map(function (t, i) { return U.el("div", { class: "step", html: "<b>" + (i + 1) + "</b><span>" + t + "</span>" }, side); });
      var clock = U.el("div", { class: "card hub-clock", style: "opacity:0" }, root);
      Pitch.icon(clock, "clock", "red");
      var days = U.el("div", { class: "big red", text: "0" }, clock);
      U.el("div", { class: "note", style: "position:static", text: C.days_es }, clock);
      var real = Pitch.fig("T2").value, wait = Pitch.fig("T8"), obs = Pitch.fig("T10");
      var facts = [[C.wait_big_es, C.wait_es, "blue"], [U.int(obs.value), C.obs_es, "yellow"]].map(function (f, i) {
        var c = U.el("div", { class: "card hub-fact", style: "left:" + (1150 + i * 340) + "px;opacity:0" }, root);
        U.el("div", { class: "big " + f[2], text: f[0] }, c);
        U.el("div", { class: "note", style: "position:static", text: f[1] }, c);
        return c;
      });

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; ring.setAttribute("opacity", e); center.style.opacity = e; });
      actors.forEach(function (n, i) { tl.at(100 + i * 120, 500, function (e) { n.style.opacity = e; n.style.transform = "scale(" + U.lerp(0.8, 1, e) + ")"; }, { ease: "backOut" }); });
      steps.forEach(function (s, i) {
        tl.at(STEP_AT[i], 500, function (e) { s.style.opacity = U.lerp(0.25, 1, e); s.className = "step" + (e > 0.5 ? " on" : ""); });
      });
      toks.forEach(function (t) {
        var a = pos(t.m[0]), b = pos(t.m[1]), spread = (t.k - (t.m[5] - 1) / 2) * 34, delay = t.k * 90;
        tl.at(t.m[2] + delay, t.m[3], function (e) {
          var x = U.lerp(a[0], b[0], e), y = U.lerp(a[1], b[1], e) - Math.sin(Math.PI * e) * 70 + spread * Math.sin(Math.PI * e);
          t.el.style.opacity = e > 0 && e < 1 ? 1 : 0;
          t.el.style.transform = "translate(" + (x - 15) + "px," + (y - 19) + "px)";
        }, { ease: "cubicInOut" });
      });
      tl.at(500, 18500, function (e) { days.textContent = U.int(real * e); clock.style.opacity = U.sub(e, 0, 0.03); }, { ease: "linear" });
      tl.at(BEATS[1] + 2600, 700, function (e) { facts[0].style.opacity = e; facts[0].style.transform = "translateY(" + (1 - e) * 20 + "px)"; }, { ease: "cubicOut" });
      tl.at(BEATS[1] + 3600, 700, function (e) { facts[1].style.opacity = e; facts[1].style.transform = "translateY(" + (1 - e) * 20 + "px)"; }, { ease: "cubicOut" });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
