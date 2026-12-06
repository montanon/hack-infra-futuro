/* Last scene: sources and links (content/sourcelist.js). `last: true` keeps it at the end of the deck,
   whatever scenes are added before it. Links are plain text on the slide (pointer events off) so a click
   never leaves the presentation. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.sources, C = N.copy_es, L = Pitch.data.sourcelist;
  Pitch.scene({
    id: "sources",
    title: N.title_es,
    slotMs: N.slotMs,
    last: true,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var groups = [];
      L.forEach(function (s) { if (groups.indexOf(s.g) < 0) groups.push(s.g); });
      var cols = [U.el("div", { class: "src-col", style: "left:110px" }, root), U.el("div", { class: "src-col", style: "left:1000px" }, root)];
      var items = [];
      groups.forEach(function (g, gi) {
        var col = cols[gi === 0 || gi === 3 ? 0 : 1];
        var box = U.el("div", { class: "src-group", style: "opacity:0" }, col);
        U.el("div", { class: "src-g", text: g }, box);
        L.filter(function (s) { return s.g === g; }).forEach(function (s) {
          var it = U.el("div", { class: "src-item" }, box);
          U.el("span", { class: "src-t", text: s.d ? s.t + " · " + s.d : s.t }, it);
          U.el("a", { class: "src-u", href: s.u, text: s.u.replace(/^https?:\/\/(www\.)?/, "") }, it);
        });
        items.push(box);
      });
      var tl = Pitch.timeline({ lengthMs: 4000 });
      tl.at(0, 500, function (e) { title.style.opacity = e; });
      items.forEach(function (b, i) {
        tl.at(300 + i * 350, 600, function (e) { b.style.opacity = e; b.style.transform = "translateY(" + (1 - e) * 16 + "px)"; }, { ease: "cubicOut" });
      });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
