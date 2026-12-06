/* Scene: how much more efficient. Only the results, no calculation on screen (the presenter asked
   to keep the method for questions; it is in GUION.md and sources.md M1-M6): two scenarios, each a
   green circle (area proportional to the saving) with its annual figure. Results are computed here
   from content/savings.js (rounded DOWN to tens, never up) and always labelled "estimación". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.savings, C = N.copy_es, S = Pitch.data.savings;
  var LEN = 7600, BEATS = [3200], RMAX = 210;

  function floorTo(v) { return Math.floor(v / S.roundDownTo + 1e-9) * S.roundDownTo; }
  Pitch.savingsModel = function () {
    var c = Pitch.fig(S.C.fig).value, sig = S.sigma.value;
    return { C: c, sigma: sig, suspended: floorTo(c * sig), results: S.scenarios.map(function (s) { return floorTo(c * sig * s.q); }) };
  };

  Pitch.scene({
    id: "savings",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "escenario-alto", label: "Revisión en cada ronda", atMs: BEATS[0] }],
    transition: { in: "wipe" },
    mount: function (root) {
      var M = Pitch.savingsModel();
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);
      var scen = S.scenarios.map(function (s, i) { return { s: s, v: M.results[i] }; }).filter(function (x) { return x.s.q > 0; });
      var top = scen[scen.length - 1].v;
      var cols = scen.map(function (x, i) {
        var r = Math.sqrt(x.v / top) * RMAX, cx = 560 + i * 800;
        var col = U.el("div", { class: "sv2-col", style: "left:" + (cx - 330) + "px;opacity:0" }, root);
        var dot = U.el("div", { class: "sv2-dot" + (i === scen.length - 1 ? " top" : ""), style: "width:" + 2 * r + "px;height:" + 2 * r + "px;left:" + (330 - r) + "px;top:" + (RMAX - r) * 2 + "px" }, col);
        var v = U.el("div", { class: "big green sv2-v", style: "top:" + (2 * RMAX + 26) + "px" }, col);
        U.el("div", { class: "sv2-y", text: C.per_year_es, style: "top:" + (2 * RMAX + 150) + "px" }, col);
        U.el("div", { class: "sv2-l", text: x.s.label_es.charAt(0).toUpperCase() + x.s.label_es.slice(1), style: "top:" + (2 * RMAX + 196) + "px" }, col);
        return { col: col, dot: dot, v: v, n: x.v };
      });
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; tag.style.opacity = e; });
      cols.forEach(function (c, i) {
        var t = i ? BEATS[0] + 200 : 500;
        tl.at(t, 500, function (e) { c.col.style.opacity = e; });
        tl.at(t + 100, 1600, function (e) { c.dot.style.transform = "scale(" + e + ")"; c.v.textContent = "≈ US$ " + U.int(c.n * e) + " M"; }, { ease: "backOut" });
      });
      tl.at(BEATS[0] + 2400, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
