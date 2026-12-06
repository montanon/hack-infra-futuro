/* Scene: what is at stake. Two columns grow from one baseline, height proportional to the
   money: approved in 2025 (N1) against waiting for a verdict now (N3), then the second one as a
   share of one year of GDP (N4, our calculation, never "share of the economy"). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-money"], C = N.copy_es;
  var LEN = 11000, BASE = 930, HMAX = 470;

  function column(root, left, cfg, max) {
    var h = (cfg.f.value / max) * HMAX;
    var col = U.el("div", { class: "mcol", style: "left:" + left + "px;top:" + (BASE - h - 210) + "px;opacity:0" }, root);
    U.el("div", { class: "mcol-k " + cfg.cls, text: cfg.kicker }, col);
    var big = U.el("div", { class: "big mcol-v " + cfg.cls }, col);
    var sub = U.el("div", { class: "mcol-s", text: cfg.sub.replace("{n}", U.int(cfg.f.count)) }, col);
    var bar = U.el("div", { class: "mcol-bar bg-" + cfg.cls, style: "left:" + left + "px;top:" + BASE + "px;height:0" }, root);
    return {
      show: function (e) { col.style.opacity = e; },
      grow: function (e) {
        bar.style.height = h * e + "px"; bar.style.top = BASE - h * e + "px";
        col.style.transform = "translateY(" + (1 - e) * h + "px)";
        big.textContent = "US$ " + U.int(cfg.f.value * e) + " M";
        sub.style.opacity = e > 0.95 ? 1 : 0;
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
      var a = column(root, 110, { f: ap, cls: "blue", kicker: C.approved_es, sub: C.approved_sub_es }, wt.value);
      var b = column(root, 660, { f: wt, cls: "yellow", kicker: C.waiting_es, sub: C.waiting_sub_es }, wt.value);
      var side = U.el("div", { class: "card mside", style: "opacity:0" }, root);
      U.el("div", { class: "panel-kicker", text: C.equals_es }, side);
      var pct = U.el("div", { class: "big yellow", text: "≈ 0 %" }, side);
      U.el("div", { class: "note", style: "position:static", text: C.gdp_es.replace("{gdp}", U.int(gdp.calc.den)) }, side);
      U.el("div", { class: "tag blue", style: "position:static;margin-top:14px", text: C.own_es }, side);
      U.el("div", { class: "mside-t", text: C.later_es }, side);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 500, a.show);
      tl.at(400, 1800, a.grow, { ease: "cubicOut" });
      tl.at(2600, 500, b.show);
      tl.at(2700, 3000, b.grow, { ease: "cubicInOut" });
      tl.at(6100, 700, function (e) { side.style.opacity = e; side.style.transform = "translateY(" + (1 - e) * 24 + "px)"; }, { ease: "cubicOut" });
      tl.at(6300, 1600, function (e) { pct.textContent = "≈ " + U.int(gdp.value * e) + " %"; }, { ease: "cubicOut" });
      tl.at(8600, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
