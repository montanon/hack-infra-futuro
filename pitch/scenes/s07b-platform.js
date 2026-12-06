/* Scene: what Territoria does as a platform. PLACEHOLDER: the team is still designing it; this slide
   only keeps its place in the order (after the demo, before the close) so it is not forgotten. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.platform, C = N.copy_es;
  Pitch.scene({
    id: "platform",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px" }, root);
      var card = U.el("div", { class: "todo-card", style: "opacity:0" }, root);
      U.el("b", { text: C.todo_es }, card);
      U.el("span", { text: C.todo_sub_es }, card);
      var tl = Pitch.timeline({ lengthMs: 1200 });
      tl.at(0, 700, function (e) { title.style.opacity = e; card.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
