/* Scene 4: where it gets stuck. Expediente tokens flow along the process and pile up at the
   ICSARA / Adenda loop; then three panels: legal deadline against real time, share of time
   waiting for the titular, and the cost of delay as a range (never one number). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-delay"], C = N.copy_es;
  var LEN = 17000;

  function panel(root, i, kicker) {
    var p = U.el("div", { class: "card panel", style: "left:" + (160 + i * 840) + "px;width:760px;opacity:0" }, root);
    U.el("div", { class: "panel-kicker", text: kicker }, p);
    return p;
  }

  Pitch.scene({
    id: "seia-delay",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var d = Pitch.diagram.create(root, C);
      Pitch.shared.diagram = d;

      var wait = Pitch.fig("T8");
      var p2 = panel(root, 0, C.wait_kicker_es);
      var pct = U.el("div", { class: "big blue", text: "0" }, p2);
      var bar = U.el("div", { class: "bar" }, p2);
      var fill = U.el("i", {}, bar);
      U.el("div", { class: "note", text: C.wait_es }, p2);

      var obs = Pitch.fig("T10");
      var p3 = panel(root, 1, C.obs_kicker_es);
      var onum = U.el("div", { class: "big yellow", text: "0" }, p3);
      U.el("div", { class: "obs-t", text: C.obs_es }, p3);
      U.el("div", { class: "note", style: "margin-top:10px", text: C.obs_sub_es.replace("{n}", U.int(obs.reports)) }, p3);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; });
      tl.at(0, 1600, function (e) { d.reveal(e); });
      tl.at(400, 9100, function (e, u) { d.flow(400 + u * 9100); });
      function show(p) { return function (e) { p.style.opacity = e; p.style.transform = "translateY(" + (1 - e) * 30 + "px)"; }; }
      tl.at(10000, 700, show(p2), { ease: "cubicOut" });
      tl.at(10600, 2200, function (e) {
        var v = wait.value * 100 * e;
        pct.textContent = C.wait_big_es;
        fill.style.width = v + "%";
      }, { ease: "cubicOut" });
      tl.at(13200, 700, show(p3), { ease: "cubicOut" });
      tl.at(13800, 2000, function (e) { onum.textContent = U.int(obs.value * e); }, { ease: "cubicOut" });
      return { timeline: tl, destroy: function () { if (Pitch.shared.diagram === d && !d.svg.isConnected) Pitch.shared.diagram = null; } };
    },
  });
})();
