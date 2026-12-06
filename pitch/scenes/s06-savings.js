/* Scene: how much more efficient, as the calculation itself (the judges asked "where does the
   money come from?"). Row 1: annual cost of delay (C1) × share of the time the expediente waits for
   the titular (σ, T8) = money lost waiting. Row 2: × the share of that wait a review avoids (q, two
   scenarios) = annual saving. Results are computed here from content/savings.js (rounded DOWN to
   tens, never up) and always labelled "estimación". One click per row. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.savings, C = N.copy_es, S = Pitch.data.savings;
  var LEN = 12000, BEATS = [5200, 8400];

  function floorTo(v) { return Math.floor(v / S.roundDownTo + 1e-9) * S.roundDownTo; }
  Pitch.savingsModel = function () {
    var c = Pitch.fig(S.C.fig).value, sig = S.sigma.value;
    return { C: c, sigma: sig, suspended: floorTo(c * sig), results: S.scenarios.map(function (s) { return floorTo(c * sig * s.q); }) };
  };

  function factor(root, left, top, w, k, cls, src) {
    var c = U.el("div", { class: "card sv-card", style: "left:" + left + "px;top:" + top + "px;width:" + w + "px;opacity:0" }, root);
    U.el("div", { class: "sv-k", text: k }, c);
    var v = U.el("div", { class: "big " + cls }, c);
    U.el("div", { class: "sv-s", text: src }, c);
    return { c: c, v: v };
  }
  function op(root, x, top, t) { return U.el("div", { class: "sv-op", text: t, style: "left:" + x + "px;top:" + top + "px;opacity:0" }, root); }
  function show(el) { return function (e) { el.style.opacity = e; el.style.transform = "translateY(" + (1 - e) * 20 + "px)"; }; }
  function usd(v) { return "US$ " + U.int(v) + " M"; }

  Pitch.scene({
    id: "savings",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "escenario-base", label: "Una revisión antes de ingresar", atMs: BEATS[0] }, { id: "escenario-alto", label: "Revisión en cada ronda", atMs: BEATS[1] }],
    transition: { in: "wipe" },
    mount: function (root) {
      var M = Pitch.savingsModel();
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);

      /* Row 1: C × σ = lost waiting */
      var a = factor(root, 110, 220, 480, C.cost_k_es, "red", S.C.tag_es);
      var x1 = op(root, 615, 280, "×");
      var b = factor(root, 700, 220, 480, C.sigma_k_es, "blue", S.sigma.tag_es);
      var e1 = op(root, 1205, 280, "=");
      var l = factor(root, 1290, 220, 520, C.lost_k_es, "red", C.per_year_es);
      l.c.classList.add("sv-result");

      /* Row 2: × q = saving, one card per scenario that saves something */
      var lead = U.el("div", { class: "sv-lead", text: C.if_es, style: "opacity:0" }, root);
      var scen = S.scenarios.map(function (s, i) { return { s: s, v: M.results[i] }; }).filter(function (x) { return x.s.q > 0; });
      var rows = scen.map(function (x, i) {
        var r = U.el("div", { class: "card sv-row" + (i === scen.length - 1 ? " top" : ""), style: "top:" + (590 + i * 170) + "px;opacity:0" }, root);
        U.el("div", { class: "sv-q", text: "× " + U.int(x.s.q * 100) + " %" }, r);
        var t = U.el("div", { class: "sv-t" }, r);
        U.el("b", { text: x.s.label_es.charAt(0).toUpperCase() + x.s.label_es.slice(1) }, t);
        U.el("span", { text: C.q_es }, t);
        var v = U.el("div", { class: "big green sv-v" }, r);
        U.el("small", { text: C.per_year_es }, r);
        return { r: r, v: v, n: x.v };
      });
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; tag.style.opacity = e; });
      tl.at(400, 600, show(a.c), { ease: "cubicOut" });
      tl.at(500, 1200, function (e) { a.v.textContent = usd(M.C * e); }, { ease: "cubicOut" });
      tl.at(1600, 400, function (e) { x1.style.opacity = e; });
      tl.at(1900, 600, show(b.c), { ease: "cubicOut" });
      tl.at(2000, 1000, function (e) { b.v.textContent = U.int(M.sigma * 100 * e) + " %"; }, { ease: "cubicOut" });
      tl.at(3200, 400, function (e) { e1.style.opacity = e; });
      tl.at(3500, 600, show(l.c), { ease: "cubicOut" });
      tl.at(3600, 1200, function (e) { l.v.textContent = "≈ " + usd(M.suspended * e); }, { ease: "cubicOut" });
      tl.at(BEATS[0] + 100, 500, show(lead));
      rows.forEach(function (r, i) {
        var t = (i ? BEATS[1] : BEATS[0]) + 500;
        tl.at(t, 600, show(r.r), { ease: "cubicOut" });
        tl.at(t + 300, 1400, function (e) { r.v.textContent = "≈ " + usd(r.n * e); }, { ease: "cubicOut" });
      });
      tl.at(BEATS[1] + 2400, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
