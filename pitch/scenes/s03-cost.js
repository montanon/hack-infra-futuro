/* Scene 3: we are losing money. Three parts the presenter clicks through: the legal deadline
   against the real time of an EIA (numbers only, T1, T2), three in four projects late (T6), and
   the investment waiting for an environmental verdict today (N3, SEA) and its size against GDP (N4). The jobs (C5) are on the
   solution side, scene "jobs". */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.cost, C = N.copy_es;
  var LEN = 14000, BEATS = [5200, 9200];
  var DAYS_PER_MONTH = 30.44;

  function stat(root, left, kicker, cls, sub) {
    var b = U.el("div", { class: "pl-stat", style: "left:" + left + "px;opacity:0" }, root);
    U.el("div", { class: "pl-k", text: kicker }, b);
    var v = U.el("div", { class: "pl-v " + cls }, b);
    U.el("div", { class: "pl-s", html: sub }, b);
    return { b: b, v: v };
  }

  Pitch.scene({
    id: "cost",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "atraso", label: "Proyectos fuera de plazo", atMs: BEATS[0] }, { id: "parada", label: "Inversión parada", atMs: BEATS[1] }],
    transition: { in: "push" },
    mount: function (root) {
      var law = Pitch.fig("T1"), real = Pitch.fig("T2"), late = Pitch.fig("T6");
      var wait = Pitch.fig("N3"), pib = Pitch.fig("N4");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var realM = Math.round(real.value / DAYS_PER_MONTH);
      var a = stat(root, 110, C.law_es, "blue", C.law_sub_es);
      var b = stat(root, 770, C.real_es, "red", C.real_sub_es.replace("{m}", U.int(realM)));
      var c = stat(root, 1340, C.late_k_es, "red", C.late_es);

      var card = U.el("div", { class: "card pl-card", style: "opacity:0" }, root);
      U.el("div", { class: "panel-kicker", text: C.cost_kicker_es }, card);
      var money = U.el("div", { class: "big red pl-money" }, card);
      U.el("div", { class: "cost-wait", text: C.cost_sub_es.replace("{n}", U.int(wait.count)).replace("{pib}", U.int(pib.value)) }, card);

      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      function show(node, dy) { return function (e) { node.style.opacity = e; node.style.transform = "translateY(" + (1 - e) * (dy || 24) + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 600, show(a.b), { ease: "cubicOut" });
      tl.at(600, 1400, function (e) { a.v.textContent = C.law_val_es.replace("{n}", U.int(law.value * e)); }, { ease: "cubicOut" });
      tl.at(2100, 600, show(b.b), { ease: "cubicOut" });
      tl.at(2400, 2400, function (e) { b.v.textContent = C.real_val_es.replace("{n}", U.int(real.value * e)); }, { ease: "cubicOut" });

      tl.at(BEATS[0] + 100, 600, show(c.b), { ease: "cubicOut" });
      tl.at(BEATS[0] + 300, 2000, function (e) { c.v.textContent = U.int(late.value * e) + " %"; }, { ease: "cubicOut" });

      tl.at(BEATS[1] + 100, 700, show(card), { ease: "cubicOut" });
      tl.at(BEATS[1] + 400, 2600, function (e) {
        money.textContent = C.cost_es.replace("{wait}", U.int(wait.value * e));
      }, { ease: "cubicInOut" });

      tl.at(BEATS[1] + 3200, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
