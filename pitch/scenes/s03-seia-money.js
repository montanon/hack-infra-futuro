/* Scene: what is at stake. Two stacks of coins (one coin = US$ 5.000 M, rounded) drop in:
   approved in 2025 (N1) against waiting for a verdict now (N3, with an hourglass); then the
   waiting money as a share of one year of GDP (N4, our calculation, never "share of the economy"). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-money"], C = N.copy_es;
  var LEN = 11000, BASE = 900, COIN = 5000, STEP = 22;

  function stack(root, left, cfg) {
    var n = Math.round(cfg.f.value / COIN);
    var coins = U.range(n).map(function (i) {
      return U.el("div", { class: "coin " + cfg.cls, style: "left:" + left + "px;top:" + (BASE - 40 - i * STEP) + "px;opacity:0" }, root);
    });
    var top = BASE - 40 - n * STEP;
    var label = U.el("div", { class: "mcol", style: "left:" + (left - 20) + "px;top:" + (top - 190) + "px;opacity:0" }, root);
    U.el("div", { class: "mcol-k " + cfg.cls, text: cfg.kicker }, label);
    var big = U.el("div", { class: "big mcol-v " + cfg.cls }, label);
    U.el("div", { class: "mcol-s", text: cfg.sub.replace("{n}", U.int(cfg.f.count)) }, label);
    return {
      coins: coins,
      drop: function (e) {
        var k = coins.length * e;
        coins.forEach(function (c, i) { var on = U.clamp(k - i, 0, 1); c.style.opacity = on; c.style.transform = "translateY(" + (1 - on) * -60 + "px)"; });
        label.style.opacity = U.sub(e, 0, 0.2);
        big.textContent = "US$ " + U.int(cfg.f.value * e) + " M";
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
      var ap = Pitch.fig("N1"), wt = Pitch.fig("N3"), gdp = Pitch.fig("N4");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      U.el("div", { class: "mbase", style: "top:" + BASE + "px" }, root);
      var a = stack(root, 180, { f: ap, cls: "blue", kicker: C.approved_es, sub: C.approved_sub_es });
      var b = stack(root, 720, { f: wt, cls: "yellow", kicker: C.waiting_es, sub: C.waiting_sub_es });
      var glass = Pitch.icon(root, "clock", "yellow money-clock", "opacity:0");
      var legend = U.el("div", { class: "note", style: "left:110px;top:" + (BASE + 16) + "px;opacity:0", text: C.coin_es.replace("{n}", U.int(COIN)) }, root);
      var side = U.el("div", { class: "card mside", style: "opacity:0" }, root);
      U.el("div", { class: "panel-kicker", text: C.equals_es }, side);
      var pct = U.el("div", { class: "big yellow", text: "≈ 0 %" }, side);
      U.el("div", { class: "note", style: "position:static", text: C.gdp_es.replace("{gdp}", U.int(gdp.calc.den)) }, side);
      U.el("div", { class: "tag blue", style: "position:static;margin-top:14px", text: C.own_es }, side);
      U.el("div", { class: "mside-t", text: C.later_es }, side);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 1600, a.drop, { ease: "cubicOut" });
      tl.at(2300, 3200, b.drop, { ease: "cubicInOut" });
      tl.at(2300, 600, function (e) { legend.style.opacity = e; });
      tl.at(5500, 600, function (e) { glass.style.opacity = e; glass.style.transform = "rotate(" + (1 - e) * -40 + "deg)"; }, { ease: "backOut" });
      tl.at(6100, 700, function (e) { side.style.opacity = e; side.style.transform = "translateY(" + (1 - e) * 24 + "px)"; }, { ease: "cubicOut" });
      tl.at(6300, 1600, function (e) { pct.textContent = "≈ " + U.int(gdp.value * e) + " %"; }, { ease: "cubicOut" });
      tl.at(8600, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
