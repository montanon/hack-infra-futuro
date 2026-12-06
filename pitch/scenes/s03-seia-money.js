/* Scene 3: the SEIA in numbers. Two counters roll up; two 10x10 waffles (one cell = 1% of
   2025 GDP) fill to 12 and 28 cells. The ratios are our calculation, never "share of the economy". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-money"], C = N.copy_es;
  var LEN = 20000;

  function column(root, x, cfg) {
    var f = Pitch.fig(cfg.fig), r = Pitch.fig(cfg.ratio);
    var box = U.el("div", { class: "money-col", style: "left:" + x + "px;opacity:0" }, root);
    U.el("div", { class: "kicker " + cfg.cls, text: cfg.kicker }, box);
    var big = U.el("div", { class: "big " + cfg.cls }, box);
    U.el("span", { class: "unit", text: "US$ " }, big);
    var num = U.el("span", {}, big);
    U.el("span", { class: "unit", text: " M" }, big);
    var sub = U.el("div", { class: "money-sub" }, box);
    var svg = U.svg("svg", { width: 394, height: 394, viewBox: "0 0 394 394", style: "left:0;top:246px" }, box);
    var cells = U.range(100).map(function (i) {
      var row = 9 - Math.floor(i / 10), col = i % 10;
      return U.svg("rect", { x: col * 40, y: row * 40, width: 34, height: 34, rx: 5, fill: "var(--c-line)", opacity: 0.55 }, svg);
    });
    var side = U.el("div", { class: "money-side", style: "left:430px;top:254px;opacity:0" }, box);
    U.el("div", { class: "eq", text: C.equals_es }, side);
    var pct = U.el("div", { class: "big " + cfg.cls }, side);
    U.el("div", { class: "note", text: C.gdp_es.replace("{gdp}", U.int(r.calc.den)) }, side);
    U.el("div", { class: "tag blue", style: "margin-top:14px", text: C.own_es }, side);
    if (cfg.ext) U.el("div", { class: "note", style: "margin-top:18px", text: C.ext_es.replace("{usd}", U.int(Pitch.fig("N10").value)).replace("{pct}", U.int(Pitch.fig("N9").value)) }, side);
    U.el("div", { class: "src", style: "left:0;top:676px", text: cfg.src }, box);
    var target = Math.round(r.value);
    return {
      box: box,
      show: function (e) { box.style.opacity = e; box.style.transform = "translateY(" + (1 - e) * 24 + "px)"; },
      count: function (e) { num.textContent = U.int(f.value * e); sub.textContent = e > 0.98 ? cfg.sub.replace("{n}", U.int(f.count)) : "\u00a0"; },
      fill: function (e) {
        var n = target * e;
        cells.forEach(function (c, i) {
          var on = U.clamp(n - i, 0, 1);
          c.setAttribute("fill", on > 0 ? "var(--c-" + cfg.color + ")" : "var(--c-line)");
          c.setAttribute("opacity", on > 0 ? 0.35 + 0.65 * on : 0.55);
        });
        side.style.opacity = U.sub(e, 0, 0.15);
        pct.textContent = "≈ " + U.int(n) + "%";
      },
    };
  }

  Pitch.scene({
    id: "seia-money",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "push" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var a = column(root, 110, { fig: "N1", ratio: "N6", cls: "blue", color: "blue", kicker: C.approved_es, sub: C.approved_sub_es, src: C.approved_src_es });
      var b = column(root, 990, { fig: "N3", ratio: "N4", cls: "yellow", color: "yellow", kicker: C.waiting_es, ext: true, sub: C.waiting_sub_es, src: C.waiting_src_es });
      var foot = U.el("div", { class: "note", style: "left:110px;right:230px;bottom:34px;opacity:0", text: C.foot_es }, root);
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(500, 700, a.show, { ease: "cubicOut" });
      tl.at(900, 2200, a.count, { ease: "cubicOut" });
      tl.at(3300, 2400, a.fill, { ease: "cubicInOut" });
      tl.at(7000, 700, b.show, { ease: "cubicOut" });
      tl.at(7400, 2600, b.count, { ease: "cubicOut" });
      tl.at(10400, 3400, b.fill, { ease: "cubicInOut" });
      tl.at(14500, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
