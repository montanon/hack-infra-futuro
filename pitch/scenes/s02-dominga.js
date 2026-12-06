/* Scene 2: Dominga, 13 years of paper. A playhead sweeps a dated axis; events draw in as it
   passes, counters count with it. The 13 pages on the axis are the ones the transition drops. */
(function () {
  "use strict";
  var U = Pitch.util;
  var D = Pitch.data.dominga, N = Pitch.data.notes.scenes.dominga, C = N.copy_es;
  var DOT = 42, AX = 640, X0 = 150, X1 = 1770, LEN = 24000 / 1.4, SWEEP = [1200, 19800];
  var t0 = Date.parse(D.filed), span = Date.parse(D.asOf) - t0;
  var DAYS = span / 86400000;
  function frac(d) { return (Date.parse(d) - t0) / span; }
  function xOf(f) { return U.lerp(X0, X1, f); }
  var COLOR = { filed: "--c-fg", reject: "--c-red", approve: "--c-green", court: "--c-blue", dispute: "--c-yellow" };

  Pitch.scene({
    id: "dominga",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "iris-pages" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var svg = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0" }, root);
      var axis = U.svg("line", { x1: X0, y1: AX, x2: X1, y2: AX, stroke: "var(--c-line)", "stroke-width": 6, "stroke-linecap": "round" }, svg);
      var prog = U.svg("line", { x1: X0, y1: AX, x2: X0, y2: AX, stroke: "var(--c-blue)", "stroke-width": 6, "stroke-linecap": "round" }, svg);
      [["2013", X0], ["2026", X1]].forEach(function (a) { U.svg("text", { x: a[1], y: AX + 78, "text-anchor": "middle", "font-size": 26, fill: "var(--c-muted)", text: a[0] }, svg); });

      var pages = U.range(13).map(function (i) {
        var x = xOf(((i + 1) * 365.25) / DAYS);
        var p = U.el("div", { class: "page", "data-landing": "", text: String(i + 1), style: "left:" + (x - 21) + "px;top:" + (AX - 27) + "px;opacity:0;transform:scale(.8)" }, root);
        return p;
      });

      var over = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0" }, root); // dots and leaders above the page tiles
      var counters = [
        { key: "years", label: C.years_es, cls: "blue" }, { key: "rej", label: C.rejections_es, cls: "red" },
        { key: "obs", label: C.obs_es, cls: "yellow" }, { key: "usd", label: C.usd_es, cls: "green" },
      ].map(function (c, i) {
        var card = U.el("div", { class: "card counter", style: "left:" + (110 + i * 424) + "px;top:190px;opacity:0" }, root);
        c.num = U.el("div", { class: "big " + c.cls, text: "0" }, card);
        U.el("div", { class: "note", text: c.label }, card);
        c.card = card;
        return c;
      });
      var byKey = {}; counters.forEach(function (c) { byKey[c.key] = c; });

      var evs = D.events.map(function (e) {
        var f = frac(e.date), x = xOf(f), up = e.side === "up", cy = up ? 525 : 740, dy = up ? -DOT : DOT, w = e.w || 310;
        var color = "var(" + COLOR[e.kind] + ")";
        var lead = U.svg("line", { x1: x, y1: AX + dy, x2: e.cx, y2: cy, stroke: color, "stroke-width": 3, "stroke-dasharray": "600", "stroke-dashoffset": 600, opacity: 0.8 }, over);
        var stem = U.svg("line", { x1: x, y1: AX, x2: x, y2: AX + dy, stroke: color, "stroke-width": 3, opacity: 0 }, over);
        var dot = U.svg("circle", { cx: x, cy: AX + dy, r: 12, fill: color, stroke: "var(--c-bg)", "stroke-width": 4, opacity: 0, "data-mark": "" }, over);
        var card = U.el("div", { class: "card ev " + e.kind, style: "left:" + (e.cx - w / 2) + "px;width:" + w + "px;opacity:0;border-color:" + color + ";" + (up ? "bottom:" + (1080 - 525) + "px" : "top:740px") }, root);
        U.el("div", { class: "ev-date", style: "color:" + color, text: e.short_es }, card);
        U.el("div", { class: "ev-text", text: e.text_es }, card);
        return { e: e, f: f, x: x, up: up, lead: lead, stem: stem, dot: dot, card: card };
      });
      var banner = U.el("div", { class: "dispute-banner", html: '<span class="tag">' + C.tag_es + "</span> " + C.dispute_es, style: "opacity:0" }, root);
      U.el("div", { class: "src", style: "left:110px;bottom:28px", text: C.source_es }, root);
      var head = U.svg("circle", { cx: X0, cy: AX, r: 11, fill: "var(--c-yellow)", opacity: 0 }, over);
      head.setAttribute("style", "filter:drop-shadow(0 0 12px var(--c-yellow))");

      var tl = Pitch.timeline({ lengthMs: LEN });
      var SP = 1.4;   // 40 % faster than the first cut: every start and duration is divided by SP
      function at(s, d, fn, o) { return tl.at(s / SP, d / SP, fn, o); }
      at(0, 800, function (e) { title.style.opacity = e; counters.forEach(function (c, i) { c.card.style.opacity = U.sub(e, i * 0.12, 0.6 + i * 0.12); }); });
      at(200, 900, function (e) { axis.setAttribute("stroke-dasharray", e < 1 ? (X1 - X0) * e + " 3000" : "none"); });
      at(0, 400, function (e) { pages.forEach(function (p) { p.style.opacity = e; p.style.transform = "scale(" + U.lerp(0.8, 1, e) + ")"; }); });
      at(1000, 700, function (e) { byKey.usd.num.textContent = U.int(Pitch.fig("D10").value * e); }, { ease: "cubicOut" });
      at(SWEEP[0], SWEEP[1], function (e, u) {
        var x = xOf(u);
        head.setAttribute("cx", x); head.setAttribute("opacity", u > 0 && u < 1 ? 1 : 0);
        prog.setAttribute("x2", x);
        var rej = 0;
        evs.forEach(function (v) {
          var a = Math.min(v.f, 0.965), r = d3.easeCubicOut(U.sub(u, a, a + 0.035));
          v.dot.setAttribute("opacity", r > 0 ? 1 : 0); v.stem.setAttribute("opacity", r > 0 ? 1 : 0); v.dot.setAttribute("r", 12 * (r > 0 ? 0.6 + 0.4 * d3.easeBackOut(r) : 0));
          v.lead.setAttribute("stroke-dashoffset", 600 * (1 - r));
          v.card.style.opacity = r;
          v.card.style.transform = "translateY(" + (v.up ? 1 : -1) * (1 - r) * 24 + "px) scale(" + U.lerp(0.92, 1, r) + ")";
          if (v.e.committee && r > 0) rej++;
        });
        byKey.rej.num.textContent = String(rej);
        byKey.years.num.textContent = U.dec((u * DAYS) / 365.25, 1);
        var obs = evs[1];
        byKey.obs.num.textContent = U.int(Pitch.fig("D2").value * d3.easeCubicOut(U.sub(u, 0, obs.f + 0.03)));
      });
      at(21500, 1400, function (e) { banner.style.opacity = e; banner.style.transform = "translateY(" + (1 - e) * 20 + "px)"; }, { ease: "cubicOut" });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
