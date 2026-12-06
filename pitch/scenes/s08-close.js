/* Scene: close. The three messages in one line each (money lost, people waiting, what can be
   avoided), then the closing sentence. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.close, C = N.copy_es;
  var LEN = 3800;

  Pitch.scene({
    id: "close",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "wipe" },
    mount: function (root) {
      var hi = Pitch.fig("C1"), jobs = Pitch.fig("C5"), save = Pitch.savingsModel().results;
      var vals = { hi: U.int(hi.value), jobs: U.int(jobs.value), save: U.int(save[save.length - 1]) };
      var lines = C.lines_es.map(function (t, i) {
        return U.el("div", { class: "close-line", style: "top:" + (250 + i * 110) + "px;opacity:0", html: t.replace(/\{(\w+)\}/g, function (_, k) { return vals[k]; }) }, root);
      });
      var main = U.el("div", { class: "close-main", text: C.main_es, style: "opacity:0" }, root);
      var brand = Pitch.brand(root, "close-brand", "opacity:0");

      var tl = Pitch.timeline({ lengthMs: LEN });
      lines.forEach(function (l, i) {
        tl.at(200 + i * 700, 700, function (e) { l.style.opacity = e; l.style.transform = "translateX(" + (1 - e) * -30 + "px)"; }, { ease: "cubicOut" });
      });
      tl.at(2500, 1000, function (e) { main.style.opacity = e; main.style.transform = "translateY(" + (1 - e) * 24 + "px)"; });
      tl.at(3300, 900, function (e) { brand.style.opacity = e; brand.style.transform = "translateX(-50%) scale(" + U.lerp(0.9, 1, e) + ")"; }, { ease: "backOut" });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
