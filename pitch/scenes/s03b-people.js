/* Scene 3b: behind every expediente, people. Two rows of person figures (one figure = 1.000 jobs)
   fill in: construction jobs and permanent jobs waiting (USS projection, C5); then the citizens'
   side: Dominga's observations (D2). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.people, C = N.copy_es;
  var LEN = 12500, PER = 1000, COLS = 20;
  var PERSON = '<svg viewBox="0 0 24 34" aria-hidden="true"><circle cx="12" cy="7" r="6.5"/><path d="M1 34v-9a11 11 0 0 1 22 0v9z"/></svg>';

  function group(root, top, n, cfg) {
    var g = U.el("div", { class: "ppl", style: "top:" + top + "px;opacity:0" }, root);
    var head = U.el("div", { class: "ppl-head" }, g);
    var num = U.el("span", { class: "big " + cfg.cls, text: "0" }, head);
    U.el("span", { class: "ppl-label", text: cfg.label }, head);
    var grid = U.el("div", { class: "ppl-grid " + cfg.cls }, g);
    var figs = U.range(Math.round(n / PER)).map(function (i) {
      return U.el("span", { class: "ppl-fig", html: PERSON, style: "left:" + (i % COLS) * 46 + "px;top:" + Math.floor(i / COLS) * 64 + "px" }, grid);
    });
    return {
      show: function (e) { g.style.opacity = e; },
      fill: function (e) {
        num.textContent = U.int(n * e);
        var k = figs.length * e;
        figs.forEach(function (f, i) { var on = U.clamp(k - i, 0, 1); f.style.opacity = on; f.style.transform = "translateY(" + (1 - on) * 14 + "px)"; });
      },
    };
  }

  Pitch.scene({
    id: "people",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var jobs = Pitch.fig("C5"), obs = Pitch.fig("D2");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.waiting_es + "</small>" }, root);
      var a = group(root, 200, jobs.value, { cls: "yellow", label: C.build_es });
      var b = group(root, 520, jobs.operation, { cls: "green", label: C.oper_es });
      var legend = U.el("div", { class: "note", style: "left:110px;top:800px;opacity:0", text: C.legend_es }, root);

      var card = U.el("div", { class: "card voices", style: "opacity:0" }, root);
      var bubbles = U.el("div", { class: "bubbles" }, card);
      var bs = U.range(9).map(function (i) { return U.el("i", { style: "left:" + (i % 3) * 92 + "px;top:" + Math.floor(i / 3) * 62 + "px;opacity:0" }, bubbles); });
      var vnum = U.el("div", { class: "big blue", text: "0" }, card);
      U.el("div", { class: "voices-t", text: C.voices_es }, card);
      U.el("div", { class: "note", style: "position:static;margin-top:14px", text: C.voices_sub_es }, card);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 500, a.show);
      tl.at(500, 3200, a.fill, { ease: "cubicInOut" });
      tl.at(3300, 500, b.show);
      tl.at(3500, 2200, b.fill, { ease: "cubicInOut" });
      tl.at(5600, 700, function (e) { legend.style.opacity = e; });
      tl.at(6800, 700, function (e) { card.style.opacity = e; card.style.transform = "translateY(" + (1 - e) * 24 + "px)"; }, { ease: "cubicOut" });
      tl.at(7100, 2200, function (e) {
        vnum.textContent = U.int(obs.value * e);
        bs.forEach(function (x, i) { x.style.opacity = U.clamp(e * bs.length - i, 0, 1); });
      }, { ease: "cubicOut" });
      tl.at(10200, 900, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
