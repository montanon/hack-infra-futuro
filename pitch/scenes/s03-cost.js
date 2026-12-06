/* Scene 3: we are losing money. Three beats the presenter clicks through: the legal deadline
   against the real time of an EIA (two rows of month tiles, like calendar pages), three in four projects late (four files, three turn
   red), and the yearly cost of waiting as a range (never one number). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.cost, C = N.copy_es;
  var LEN = 15500, BEATS = [6400, 10200];
  var DAYS_PER_MONTH = 30.44;
  var LAW_CAL = 168; // 120 días hábiles ≈ 24 semanas ≈ 168 días corridos ≈ 6 meses (tile count only)

  /* A row of month tiles (calendar pages): n tiles fill one by one. */
  function months(root, top, cfg) {
    var r = U.el("div", { class: "cal-row", style: "top:" + top + "px;opacity:0" }, root);
    U.el("div", { class: "cost-k", text: cfg.kicker }, r);
    var val = U.el("div", { class: "cost-v " + cfg.cls }, r);
    U.el("div", { class: "cost-s", text: cfg.sub }, r);
    /* The tiles are centred on the big number (.cost-v, whose middle is ~80 px into the row). */
    var rows = Math.ceil(cfg.n / 13), gridH = rows * 74 - 12;
    var grid = U.el("div", { class: "cal-grid", style: "top:" + (80 - gridH / 2) + "px" }, r);
    var tiles = U.range(cfg.n).map(function (i) {
      var t = U.el("i", { class: "cal " + cfg.cls, style: "left:" + (i % 13) * 88 + "px;top:" + Math.floor(i / 13) * 74 + "px;opacity:0" }, grid);
      return t;
    });
    return { r: r, val: val, fill: function (e) { var k = tiles.length * e; tiles.forEach(function (t, i) { var on = U.clamp(k - i, 0, 1); t.style.opacity = on; t.style.transform = "scale(" + U.lerp(0.6, 1, on) + ")"; }); } };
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
      var lawM = Math.round(LAW_CAL / DAYS_PER_MONTH), realM = Math.round(real.value / DAYS_PER_MONTH);
      var a = months(root, 180, { kicker: C.law_es, sub: C.law_sub_es, cls: "blue", n: lawM });
      var b = months(root, 355, { kicker: C.real_es, sub: C.real_sub_es.replace("{m}", U.int(realM)), cls: "red", n: realM });

      var lateBox = U.el("div", { class: "late", style: "opacity:0" }, root);
      var files = U.el("div", { class: "late-files" }, lateBox);
      var icons = U.range(4).map(function () { return U.el("i", {}, files); });
      var latePct = U.el("div", { class: "big red", text: "0 %" }, lateBox);
      U.el("div", { class: "late-t", html: C.late_es }, lateBox);

      var card = U.el("div", { class: "card cost-card", style: "opacity:0" }, root);
      U.el("div", { class: "panel-kicker", text: C.cost_kicker_es }, card);
      var money = U.el("div", { class: "big red cost-money" }, card);
      U.el("div", { class: "cost-wait", text: C.cost_sub_es.replace("{wait}", U.int(wait.value)).replace("{day}", U.dec(Pitch.fig("C1").value / 365, 1)) }, card);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      function show(node, dy) { return function (e) { node.style.opacity = e; node.style.transform = "translateY(" + (1 - e) * (dy || 24) + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 600, show(a.r), { ease: "cubicOut" });
      tl.at(600, 1400, function (e) { a.val.textContent = C.law_val_es.replace("{n}", U.int(law.value * e)); a.fill(e); }, { ease: "cubicOut" });
      tl.at(2300, 600, show(b.r), { ease: "cubicOut" });
      tl.at(2600, 3400, function (e) { b.val.textContent = C.real_val_es.replace("{n}", U.int(real.value * e)); b.fill(e); }, { ease: "linear" });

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
