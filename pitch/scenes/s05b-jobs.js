/* Scene: on the solution side, what a project that moves forward brings: water and energy on
   time, communities with an answer (no figures for those), and the jobs that are waiting today (C5, USS projection if the delayed projects were approved: construction and
   permanent, one figure = 1.000 jobs). It does not claim Territoria creates them. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.jobs, C = N.copy_es;
  var LEN = 8200, PER = 1000, COLS = 20;
  var PERSON = '<svg viewBox="0 0 24 34" aria-hidden="true"><circle cx="12" cy="7" r="6.5"/><path d="M1 34v-9a11 11 0 0 1 22 0v9z"/></svg>';

  function jobs(root, top, n, cls, label) {
    var g = U.el("div", { class: "pl-jobs", style: "top:" + top + "px;opacity:0" }, root);
    var head = U.el("div", { class: "pl-jobs-h" }, g);
    var num = U.el("span", { class: "big " + cls, text: "0" }, head);
    U.el("span", { class: "pl-jobs-l", text: label }, head);
    var grid = U.el("div", { class: "pl-grid big " + cls }, g);
    var figs = U.range(Math.round(n / PER)).map(function (i) {
      return U.el("span", { class: "ppl-fig", html: PERSON, style: "left:" + (i % COLS) * 56 + "px;top:" + Math.floor(i / COLS) * 90 + "px" }, grid);
    });
    return {
      g: g,
      fill: function (e) {
        num.textContent = U.int(n * e);
        var k = figs.length * e;
        figs.forEach(function (f, i) { var on = U.clamp(k - i, 0, 1); f.style.opacity = on; f.style.transform = "translateY(" + (1 - on) * 14 + "px)"; });
      },
    };
  }

  Pitch.scene({
    id: "jobs",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var job = Pitch.fig("C5");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var j1 = jobs(root, 200, job.value, "yellow", C.build_es);
      var j2 = jobs(root, 560, job.operation, "green", C.oper_es);
      var more = C.more_es.map(function (m, i) {
        var c = U.el("div", { class: "card more", style: "top:" + (240 + i * 190) + "px;opacity:0" }, root);
        Pitch.icon(c, m[0], m[2]);
        U.el("b", { text: m[1] }, c);
        return c;
      });
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es }, root);
      function show(node) { return function (e) { node.style.opacity = e; node.style.transform = "translateY(" + (1 - e) * 12 + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; });
      tl.at(300, 500, show(j1.g));
      tl.at(500, 2800, j1.fill, { ease: "cubicInOut" });
      tl.at(2600, 500, show(j2.g));
      tl.at(2800, 2200, j2.fill, { ease: "cubicInOut" });
      more.forEach(function (m, i) { tl.at(5000 + i * 450, 600, show(m), { ease: "cubicOut" }); });
      tl.at(6400, 800, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
