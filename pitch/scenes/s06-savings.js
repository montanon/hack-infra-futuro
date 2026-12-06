/* Scene: how much more efficient. One headline (the high scenario), three scenario bars and the
   model in words: ahorro anual ≈ C × σ × q, no symbols on screen. Results are computed here from content/savings.js (rounded DOWN to
   tens, never up) and always labelled "estimación". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.savings, C = N.copy_es, S = Pitch.data.savings;
  var LEN = 11000, TRACK = 800;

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

      var bars = S.scenarios.map(function (s, i) {
        var row = U.el("div", { class: "scen", style: "top:" + (520 + i * 104) + "px;opacity:0" }, root);
        U.el("div", { class: "scen-q", text: s.label_es.charAt(0).toUpperCase() + s.label_es.slice(1) }, row);
        var track = U.el("div", { class: "scen-track" }, row);
        var fill = U.el("i", {}, track);
        var val = U.el("div", { class: "scen-val num" }, row);
        return { row: row, fill: fill, val: val, v: M.results[i] };
      });
      var how = U.el("div", { class: "save-how", style: "opacity:0", text: C.how_es.replace("{c}", U.int(M.C)).replace("{s}", U.int(M.sigma * 100)) }, root);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; });
      tl.at(400, 800, function (e) { tag.style.opacity = e; });
      tl.at(600, 700, function (e) { head.style.opacity = e; head.style.transform = "translateY(" + (1 - e) * 24 + "px)"; }, { ease: "cubicOut" });
      tl.at(800, 2400, function (e) { headNum.textContent = "US$ " + U.int(top * e) + " M"; }, { ease: "cubicOut" });
      bars.forEach(function (b, i) {
        var t = 3600 + i * 1500;
        tl.at(t, 500, function (e) { b.row.style.opacity = e; });
        tl.at(t + 200, 1300, function (e) {
          b.fill.style.width = (b.v / top) * TRACK * e + "px";
          b.val.textContent = b.v ? "≈ US$ " + U.int(b.v * e) + " M" : "US$ 0";
        }, { ease: "cubicOut" });
      });
      tl.at(8600, 900, function (e) { how.style.opacity = e; });
      tl.at(9600, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
