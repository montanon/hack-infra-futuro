/* Scene: close. Straight to the point: the cost line, then the impact sentence. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.close, C = N.copy_es;
  var LEN = 3000;

  Pitch.scene({
    id: "close",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "wipe" },
    mount: function (root) {
      var lo = Pitch.fig("C2"), hi = Pitch.fig("C1");
      var kicker = U.el("div", { class: "close-kicker", html: C.kicker_es.replace("{lo}", U.int(lo.value)).replace("{hi}", U.int(hi.value)), style: "opacity:0" }, root);
      var main = U.el("div", { class: "close-main", text: C.main_es, style: "opacity:0" }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(300, 900, function (e) { kicker.style.opacity = e; kicker.style.transform = "translateY(" + (1 - e) * 20 + "px)"; });
      tl.at(1300, 1000, function (e) { main.style.opacity = e; main.style.transform = "translateY(" + (1 - e) * 24 + "px)"; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
