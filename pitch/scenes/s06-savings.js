/* Scene: how much more efficient. One headline (the high scenario), three scenario circles (area
   proportional to the saving) and the
   model in words: ahorro anual ≈ C × σ × q, no symbols on screen. Results are computed here from content/savings.js (rounded DOWN to
   tens, never up) and always labelled "estimación". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.savings, C = N.copy_es, S = Pitch.data.savings;
  var LEN = 11000;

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
      var M = Pitch.savingsModel(), top = M.results[M.results.length - 1];
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);
      var head = U.el("div", { class: "save-head", style: "opacity:0" }, root);
      U.el("span", { class: "save-pre", text: C.head_es + " " }, head);
      var headNum = U.el("span", { class: "big green" }, head);
      U.el("div", { class: "save-sub", text: C.head_sub_es }, head);

      var RMAX = 190;
      var bars = S.scenarios.map(function (s, i) {
        var r = s.q ? Math.sqrt(M.results[i] / top) * RMAX : 60, cx = 420 + i * 560;
        var row = U.el("div", { class: "bub-col", style: "left:" + (cx - 160) + "px;opacity:0" }, root);
        var circle = U.el("div", { class: "bub" + (s.q ? "" : " empty"), style: "width:" + 2 * r + "px;height:" + 2 * r + "px;left:" + (160 - r) + "px;top:" + (RMAX - r) * 2 + "px" }, row);
        var val = U.el("div", { class: "bub-v num", style: "top:" + (2 * RMAX + 16) + "px" }, row);
        U.el("div", { class: "bub-l", text: s.label_es.charAt(0).toUpperCase() + s.label_es.slice(1), style: "top:" + (2 * RMAX + 70) + "px" }, row);
        return { row: row, fill: circle, val: val, v: M.results[i] };
      });
      var how = U.el("div", { class: "save-how", style: "opacity:0", text: C.how_es.replace("{c}", U.int(M.C)).replace("{s}", U.int(M.sigma * 100)) }, root);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; });
      tl.at(400, 800, function (e) { tag.style.opacity = e; });
      tl.at(600, 700, function (e) { head.style.opacity = e; head.style.transform = "translateY(" + (1 - e) * 24 + "px)"; }, { ease: "cubicOut" });
      tl.at(800, 2400, function (e) { headNum.textContent = "US$ " + U.int(top * e) + " M"; }, { ease: "cubicOut" });
      bars.forEach(function (b, i) {
        var t = 3200 + i * 1500;
        tl.at(t, 500, function (e) { b.row.style.opacity = e; });
        tl.at(t + 200, 1300, function (e) {
          b.fill.style.transform = "scale(" + e + ")";
          b.val.textContent = b.v ? "≈ US$ " + U.int(b.v * e) + " M" : "US$ 0";
        }, { ease: "backOut" });
      });
      tl.at(8600, 900, function (e) { how.style.opacity = e; });
      tl.at(9600, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
