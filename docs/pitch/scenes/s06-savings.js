/* Scene 6: how much could be avoided. An explicit model, formula and inputs on screen:
   Ahorro anual ≈ C × σ × q. Results are computed here from content/savings.js (rounded DOWN to
   tens, never up) and always labelled "estimación". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.savings, C = N.copy_es, S = Pitch.data.savings;
  var LEN = 17000, TRACK = 800;

  function floorTo(v) { return Math.floor(v / S.roundDownTo + 1e-9) * S.roundDownTo; }
  Pitch.savingsModel = function () {
    var c = Pitch.fig(S.C.fig).value, sig = S.sigma.value;
    return { C: c, sigma: sig, suspended: floorTo(c * sig), results: S.scenarios.map(function (s) { return floorTo(c * sig * s.q); }) };
  };

  Pitch.scene({
    id: "savings",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "modelo", label: "Fórmula e insumos", atMs: 8500 }],
    transition: { in: "wipe" },
    mount: function (root) {
      var M = Pitch.savingsModel();
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);
      var formula = U.el("div", { class: "formula" }, root);
      var parts = [["Ahorro anual", ""], ["≈", "muted"], ["C", "blue"], ["×", "muted"], ["σ", "yellow"], ["×", "muted"], ["q", "green"]].map(function (p) {
        return U.el("span", { class: p[1], text: p[0], style: "opacity:0" }, formula);
      });

      var inputs = [
        { sym: "C", cls: "blue", name: C.c_es, value: function (e) { return U.int(M.C * e); }, pre: "US$ ", post: " M", tag: C.c_tag_es },
        { sym: "σ", cls: "yellow", name: C.sigma_es, value: function (e) { return U.dec(M.sigma * e, 2); }, pre: "", post: "", tag: C.sigma_tag_es },
        { sym: "q", cls: "green", name: C.q_es, value: function (e) { return e < 1 ? U.int(34 * e) : S.scenarios.map(function (s) { return U.int(s.q * 100); }).join(" · "); }, pre: "", post: " %", tag: C.q_tag_es },
      ].map(function (c, i) {
        var card = U.el("div", { class: "card input", style: "left:" + (110 + i * 575) + "px;opacity:0" }, root);
        U.el("div", { class: "sym " + c.cls, text: c.sym }, card);
        U.el("div", { class: "note", text: c.name }, card);
        var v = U.el("div", { class: "val num " + c.cls }, card);
        U.el("div", { class: "src", text: c.tag }, card);
        c.card = card; c.v = v;
        return c;
      });

      var bridge = U.el("div", { class: "bridge", style: "opacity:0" }, root);
      var bridgeNum = U.el("b", { class: "num yellow" }, bridge);
      U.el("span", { text: " " + C.bridge_es }, bridge);

      var bars = S.scenarios.map(function (s, i) {
        var row = U.el("div", { class: "scen", style: "top:" + (735 + i * 88) + "px;opacity:0" }, root);
        U.el("div", { class: "scen-q", html: "<b class='green'>q = " + U.int(s.q * 100) + " %</b> <span class='note'>" + s.label_es + "</span>" }, row);
        var track = U.el("div", { class: "scen-track" }, row);
        var fill = U.el("i", {}, track);
        var val = U.el("div", { class: "scen-val num" }, row);
        return { row: row, fill: fill, val: val, v: M.results[i] };
      });
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; });
      tl.at(500, 800, function (e) { tag.style.opacity = e; });
      parts.forEach(function (p, i) {
        tl.at(700 + i * 330, 500, function (e) { p.style.opacity = e; p.style.transform = "translateY(" + (1 - e) * 26 + "px)"; }, { ease: "cubicOut" });
      });
      inputs.forEach(function (c, i) {
        tl.at(3200 + i * 1700, 700, function (e) { c.card.style.opacity = e; c.card.style.transform = "translateY(" + (1 - e) * 30 + "px)"; }, { ease: "cubicOut" });
        tl.at(3500 + i * 1700, 1200, function (e) { c.v.textContent = c.pre + c.value(e) + c.post; }, { ease: "cubicOut" });
      });
      tl.at(8900, 700, function (e) { bridge.style.opacity = e; });
      tl.at(8900, 1400, function (e) { bridgeNum.textContent = "≈ US$ " + U.int(M.suspended * e) + " M"; }, { ease: "cubicOut" });
      bars.forEach(function (b, i) {
        var t = 10500 + i * 1900;
        tl.at(t, 500, function (e) { b.row.style.opacity = e; });
        tl.at(t + 200, 1500, function (e) {
          b.fill.style.width = (b.v / M.suspended) * TRACK * e + "px";
          b.val.textContent = b.v ? "≈ US$ " + U.int(b.v * e) + " M" : "US$ 0";
          b.val.style.opacity = e > 0 ? 1 : 0;
        }, { ease: "cubicOut" });
      });
      tl.at(15600, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
