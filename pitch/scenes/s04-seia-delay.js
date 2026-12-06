/* Scene 4: where it gets stuck. Expediente tokens flow along the process and pile up at the
   ICSARA / Adenda loop; then three panels: legal deadline against real time, share of time
   waiting for the titular, and the cost of delay as a range (never one number). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes["seia-delay"], C = N.copy_es;
  var LEN = 17000, SCALE_MAX = 3000;

  function panel(root, i, kicker) {
    var p = U.el("div", { class: "card panel", style: "left:" + (160 + i * 840) + "px;width:760px;opacity:0" }, root);
    U.el("div", { class: "panel-kicker", text: kicker }, p);
    return p;
  }

  Pitch.scene({
    id: "seia-delay",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "pila", label: "Se acumulan", atMs: 9500 }],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var d = Pitch.diagram.create(root, C);
      Pitch.shared.diagram = d;

      var wait = Pitch.fig("T8"), hi = Pitch.fig("C1"), lo = Pitch.fig("C2");
      var p2 = panel(root, 0, C.wait_kicker_es);
      var shares = wait.cases.map(function (c) { return c.share * 100; });
      var pct = U.el("div", { class: "big blue", text: "0" }, p2);
      var bar = U.el("div", { class: "bar" }, p2);
      var fill = U.el("i", {}, bar);
      U.el("div", { class: "note", text: C.wait_es }, p2);

      var p3 = panel(root, 1, C.cost_kicker_es);
      var rng = U.el("div", { class: "big yellow range", text: "" }, p3);
      var track = U.el("div", { class: "bar track" }, p3);
      var seg = U.el("i", { class: "seg-yellow" }, track);
      var lbl = U.el("div", { class: "row lbl" }, p3);
      U.el("span", { html: "<b>US$ " + U.int(lo.value) + " M</b><br>" + C.cost_lo_es }, lbl);
      U.el("span", { html: "<b>US$ " + U.int(hi.value) + " M</b><br>" + C.cost_hi_es }, lbl);

      U.el("div", { class: "note", style: "margin-top:16px", text: C.cost_note_es }, p3);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; });
      tl.at(0, 1600, function (e) { d.reveal(e); });
      tl.at(400, 9100, function (e, u) { d.flow(400 + u * 9100); });
      function show(p) { return function (e) { p.style.opacity = e; p.style.transform = "translateY(" + (1 - e) * 30 + "px)"; }; }
      tl.at(10000, 700, show(p2), { ease: "cubicOut" });
      tl.at(10600, 2200, function (e) {
        var v = wait.value * 100 * e;
        pct.textContent = U.int(shares[1] * e) + "–" + U.int(shares[0] * e) + " %";
        fill.style.width = v + "%";
      }, { ease: "cubicOut" });
      tl.at(13200, 700, show(p3), { ease: "cubicOut" });
      tl.at(13800, 2600, function (e) {
        var b = lo.value + (hi.value - lo.value) * e;
        rng.innerHTML = C.cost_head_es.replace("{lo}", U.int(lo.value)).replace("{hi}", U.int(b));
        seg.style.left = (lo.value / SCALE_MAX) * 100 + "%";
        seg.style.width = ((b - lo.value) / SCALE_MAX) * 100 + "%";
      }, { ease: "cubicInOut" });
      return { timeline: tl, destroy: function () { if (Pitch.shared.diagram === d && !d.svg.isConnected) Pitch.shared.diagram = null; } };
    },
  });
})();
