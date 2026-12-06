/* Scene 3: we are losing money. Three beats the presenter clicks through: the legal deadline
   against the real time of an EIA (two bars), three in four projects late (four files, three turn
   red), and the yearly cost of waiting as a range (never one number). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.cost, C = N.copy_es;
  var LEN = 15500, BEATS = [6400, 10200];
  var TRACK = 1150, REAL_MAX = 790;
  var LAW_CAL = 168; // 120 días hábiles ≈ 24 semanas ≈ 168 días corridos: only the bar length, never shown as a number

  function row(root, top, cfg) {
    var r = U.el("div", { class: "cost-row", style: "top:" + top + "px;opacity:0" }, root);
    U.el("div", { class: "cost-k", text: cfg.kicker }, r);
    var val = U.el("div", { class: "cost-v " + cfg.cls }, r);
    U.el("div", { class: "cost-s", text: cfg.sub }, r);
    var track = U.el("div", { class: "cost-track" }, r);
    var fill = U.el("i", { class: "bg-" + cfg.cls }, track);
    return { r: r, val: val, fill: fill };
  }

  Pitch.scene({
    id: "cost",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "atraso", label: "Proyectos fuera de plazo", atMs: BEATS[0] }, { id: "costo", label: "Costo anual", atMs: BEATS[1] }],
    transition: { in: "push" },
    mount: function (root) {
      var law = Pitch.fig("T1"), real = Pitch.fig("T2"), late = Pitch.fig("T6");
      var lo = Pitch.fig("C2"), hi = Pitch.fig("C1"), wait = Pitch.fig("N3");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var a = row(root, 215, { kicker: C.law_es, sub: C.law_sub_es, cls: "blue" });
      var b = row(root, 385, { kicker: C.real_es, sub: C.real_sub_es, cls: "red" });

      var lateBox = U.el("div", { class: "late", style: "opacity:0" }, root);
      var files = U.el("div", { class: "late-files" }, lateBox);
      var icons = U.range(4).map(function () { return U.el("i", {}, files); });
      var latePct = U.el("div", { class: "big red", text: "0 %" }, lateBox);
      U.el("div", { class: "late-t", html: C.late_es }, lateBox);

      var card = U.el("div", { class: "card cost-card", style: "opacity:0" }, root);
      U.el("div", { class: "panel-kicker", text: C.cost_kicker_es }, card);
      var money = U.el("div", { class: "big yellow cost-money" }, card);
      U.el("div", { class: "cost-wait", text: C.cost_sub_es.replace("{wait}", U.int(wait.value)) }, card);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      function show(node, dy) { return function (e) { node.style.opacity = e; node.style.transform = "translateY(" + (1 - e) * (dy || 24) + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 600, show(a.r), { ease: "cubicOut" });
      tl.at(600, 1400, function (e) {
        a.val.textContent = C.law_val_es.replace("{n}", U.int(law.value * e));
        a.fill.style.width = (LAW_CAL / REAL_MAX) * TRACK * e + "px";
      }, { ease: "cubicOut" });
      tl.at(2300, 600, show(b.r), { ease: "cubicOut" });
      tl.at(2600, 3200, function (e) {
        b.val.textContent = C.real_val_es.replace("{n}", U.int(real.value * e));
        b.fill.style.width = (real.value / REAL_MAX) * TRACK * e + "px";
      }, { ease: "cubicInOut" });

      tl.at(BEATS[0] + 100, 600, show(lateBox), { ease: "cubicOut" });
      tl.at(BEATS[0] + 400, 2200, function (e) {
        latePct.textContent = U.int(late.value * e) + " %";
        icons.forEach(function (ic, i) { ic.className = i < 3 && e > (i + 1) / 3.3 ? "on" : ""; });
      }, { ease: "cubicOut" });

      tl.at(BEATS[1] + 100, 700, show(card), { ease: "cubicOut" });
      tl.at(BEATS[1] + 400, 2600, function (e) {
        money.textContent = C.cost_es.replace("{lo}", U.int(lo.value * Math.min(1, e * 2))).replace("{hi}", U.int(lo.value + (hi.value - lo.value) * e));
      }, { ease: "cubicInOut" });
      tl.at(BEATS[1] + 3400, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
