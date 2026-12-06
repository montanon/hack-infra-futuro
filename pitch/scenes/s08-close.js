/* Scene 8: close. The pile of expedientes from scene 4 spreads into a row and collapses into a
   single line; the cost line and the impact sentence appear. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.close, C = N.copy_es;
  var LEN = 7200;

  Pitch.scene({
    id: "close",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "wipe" },
    mount: function (root) {
      var lo = Pitch.fig("C2"), hi = Pitch.fig("C1");
      var toks = U.range(16).map(function (i) {
        var p = U.el("div", { class: "page", style: "opacity:0" }, root);
        p.style.transform = "translate(-9999px,0)";
        return { el: p, i: i, sx: 960 - 90 + (i % 4) * 60, sy: 330 - Math.floor(i / 4) * 70, rx: 140 + (i / 15) * 1640 };
      });
      var line = U.el("div", { class: "close-line", style: "left:960px;width:0" }, root);
      var kicker = U.el("div", { class: "close-kicker", html: C.kicker_es.replace("{lo}", U.int(lo.value)).replace("{hi}", U.int(hi.value)), style: "opacity:0" }, root);
      var main = U.el("div", { class: "close-main", text: C.main_es, style: "opacity:0" }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 1200, function (e) {
        toks.forEach(function (t) {
          t.el.style.opacity = e;
          t.el.style.transform = "translate(" + (t.sx - 21) + "px," + (t.sy - 27) + "px)";
        });
      });
      tl.at(1400, 2200, function (e) {
        toks.forEach(function (t) {
          var x = U.lerp(t.sx, t.rx, e), y = U.lerp(t.sy, 250, e);
          t.el.style.transform = "translate(" + (x - 21) + "px," + (y - 27) + "px) rotate(" + (1 - e) * (U.rand(t.i) - 0.5) * 40 + "deg)";
        });
      }, { ease: "cubicInOut" });
      tl.at(3400, 1200, function (e) {
        toks.forEach(function (t) { t.el.style.opacity = 1 - e; t.el.style.filter = "blur(" + e * 6 + "px)"; });
        line.style.left = 960 - e * 840 + "px"; line.style.width = e * 1680 + "px"; line.style.opacity = 1;
      }, { ease: "cubicInOut" });
      tl.at(4300, 900, function (e) { kicker.style.opacity = e; kicker.style.transform = "translateY(" + (1 - e) * 20 + "px)"; });
      tl.at(5200, 1000, function (e) { main.style.opacity = e; main.style.transform = "translateY(" + (1 - e) * 24 + "px)"; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
