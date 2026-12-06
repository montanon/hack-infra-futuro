/* Scene: the team, after the close. Four round photos with names (media/team/, inlined in the
   single-file build through Pitch.media), what the team brings, a call to action and thanks. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.team, C = N.copy_es;
  var LEN = 5200, D = 300, GAP = 110;

  Pitch.scene({
    id: "team",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var brand = Pitch.brand(root, "close-brand team-brand", "opacity:0");
      var sub = U.el("div", { class: "team-sub", text: C.subtitle_es, style: "opacity:0" }, root);
      var n = C.people_es.length, x0 = (1920 - (n * D + (n - 1) * GAP)) / 2;
      var cards = C.people_es.map(function (p, i) {
        var c = U.el("div", { class: "team-p", style: "left:" + (x0 + i * (D + GAP)) + "px;opacity:0" }, root);
        U.el("img", { src: (Pitch.media && Pitch.media[p[1]]) || p[1], alt: p[0] }, c);
        U.el("b", { text: p[0] }, c);
        return c;
      });
      var cta = U.el("div", { class: "team-cta", text: C.cta_es, style: "opacity:0" }, root);
      var thanks = U.el("div", { class: "team-thanks", text: C.thanks_es, style: "opacity:0" }, root);
      function show(el, dy) { return function (e) { el.style.opacity = e; el.style.transform = "translateY(" + (1 - e) * (dy || 18) + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { brand.style.opacity = e; sub.style.opacity = e; });
      cards.forEach(function (c, i) { tl.at(400 + i * 250, 600, show(c), { ease: "backOut" }); });
      tl.at(2200, 700, show(cta), { ease: "cubicOut" });
      tl.at(3000, 800, show(thanks), { ease: "cubicOut" });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
