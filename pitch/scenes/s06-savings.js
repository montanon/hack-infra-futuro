/* Scene: how much more efficient. One scenario (q = 13 %): the big green circle with its annual figure,
   and on the left the formula C × σ × q with its inputs and a legend (sources.md
   M1-M6). Results are computed here from content/savings.js (rounded DOWN to tens, never up) and
   labelled "cálculo propio". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.savings, C = N.copy_es, S = Pitch.data.savings;
  var LEN = 6000, R = 210, CX = 1400;

  function floorTo(v) { return Math.floor(v / S.roundDownTo + 1e-9) * S.roundDownTo; }
  Pitch.savingsModel = function () {
    var c = Pitch.fig(S.C.fig).value, sig = S.sigma.value;
    return { C: c, sigma: sig, suspended: floorTo(c * sig), results: S.scenarios.map(function (s) { return floorTo(c * sig * s.q); }) };
  };

  Pitch.scene({
    id: "savings",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "wipe" },
    mount: function (root) {
      var M = Pitch.savingsModel();
      var i = S.scenarios.findIndex(function (s) { return s.q > 0; }), sc = S.scenarios[i], n = M.results[i];
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);
      var col = U.el("div", { class: "sv2-col", style: "left:" + (CX - 330) + "px;top:200px;opacity:0" }, root);
      var dot = U.el("div", { class: "sv2-dot top", style: "width:" + 2 * R + "px;height:" + 2 * R + "px;left:" + (330 - R) + "px;top:0" }, col);
      var v = U.el("div", { class: "big green sv2-v", style: "top:" + (2 * R + 20) + "px" }, col);
      U.el("div", { class: "sv2-y", text: C.per_year_es, style: "top:" + (2 * R + 126) + "px" }, col);
      U.el("div", { class: "sv2-l", text: sc.label_es.charAt(0).toUpperCase() + sc.label_es.slice(1), style: "left:-100px;right:-100px;top:" + (2 * R + 166) + "px" }, col);

      var calc = U.el("div", { class: "sv2-calc", style: "opacity:0" }, root);
      var vals = ["US$ " + U.int(M.C) + " M", U.dec(M.sigma, 2), U.int(sc.q * 100) + " %"];
      var syms = " ".repeat(24).split("");
      [10, 17, 23].forEach(function (c, k) { syms[c] = C.legend_es[k].sym; });
      syms[14] = syms[20] = "×";
      syms = syms.join("");
      [syms, "= " + vals.join(" × "), "≈ US$ " + U.int(n) + " M"].forEach(function (t, k) {
        U.el("div", { class: "sv2-f" + (k === 2 ? " green" : ""), text: t }, calc);
      });
      var leg = U.el("div", { class: "sv2-leg" }, calc);
      C.legend_es.forEach(function (l) { U.el("div", { html: "<b>" + l.sym + ":</b> " + l.label + (l.src ? " (" + l.src + ")" : "") }, leg); });
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; tag.style.opacity = e; });
      tl.at(500, 500, function (e) { col.style.opacity = e; });
      tl.at(600, 1600, function (e) { dot.style.transform = "scale(" + e + ")"; v.textContent = "≈ US$ " + U.int(n * e) + " M"; }, { ease: "backOut" });
      tl.at(2400, 800, function (e) { calc.style.opacity = e; });
      tl.at(3000, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
