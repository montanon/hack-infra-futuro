/* Scene: how Territoria differs from today's process, for whoever files a project. Three rows:
   when you learn what to fix (the 53 days of the measured case, AG1), who sees the expediente,
   and what to do next. First the "today" side of row one, then Territoria's answer, then the
   other two rows. One click per part. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.compare, C = N.copy_es;
  var LEN = 5600, BEATS = [2200, 3600], Y0 = 370, RH = 190;

  Pitch.scene({
    id: "compare",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "antes", label: "Con Territoria, antes", atMs: BEATS[0] }, { id: "todos", label: "El mismo expediente", atMs: BEATS[1] }],
    transition: { in: "fade" },
    mount: function (root) {
      var ag1 = Pitch.fig("AG1");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var hBefore = U.el("div", { class: "cmp-h", text: C.before_es, style: "left:620px;opacity:0" }, root);
      var hAfter = U.el("div", { class: "cmp-h green", style: "left:1220px;opacity:0" }, root);
      Pitch.brand(hAfter);
      var rows = C.rows_es.map(function (r, i) {
        var top = Y0 + i * RH;
        return {
          q: U.el("div", { class: "cmp-q", text: r[0], style: "top:" + top + "px;opacity:0" }, root),
          a: U.el("div", { class: "card cmp-a", text: r[1].replace("{n}", U.int(ag1.value)), style: "top:" + top + "px;opacity:0" }, root),
          b: U.el("div", { class: "card cmp-b", text: r[2], style: "top:" + top + "px;opacity:0" }, root),
        };
      });
      function show(el) { return function (e) { el.style.opacity = e; el.style.transform = "translateY(" + (1 - e) * 16 + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; hBefore.style.opacity = e; });
      tl.at(500, 600, show(rows[0].q), { ease: "cubicOut" });
      tl.at(900, 600, show(rows[0].a), { ease: "cubicOut" });
      tl.at(BEATS[0] + 100, 600, function (e) { hAfter.style.opacity = e; });
      tl.at(BEATS[0] + 300, 700, show(rows[0].b), { ease: "backOut" });
      [1, 2].forEach(function (i, k) {
        var t = BEATS[1] + 100 + k * 700;
        tl.at(t, 600, show(rows[i].q), { ease: "cubicOut" });
        tl.at(t + 150, 600, show(rows[i].a), { ease: "cubicOut" });
        tl.at(t + 300, 700, show(rows[i].b), { ease: "backOut" });
      });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
