/* Scene 5: the solution. Scene 4's diagram is adopted (same SVG nodes): the loop straightens,
   the nodes slide down, the pile turns into an even stream and a recommendation grows at every
   stage. Everything here is a proposal, and the slide says so. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.solution, C = N.copy_es, P = Pitch.data.notes.scenes["seia-delay"].copy_es;
  var LEN = 14000;

  Pitch.scene({
    id: "solution",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "morph" },
    mount: function (root) {
      var d = Pitch.shared.diagram;
      if (d && d.svg.isConnected) root.appendChild(d.svg);
      else d = Pitch.diagram.create(root, P);
      Pitch.shared.diagram = d;
      d.reveal(1); d.flow(1e9);
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);
      var br = [[0, 0, C.brackets_es[0]], [1, 2, C.brackets_es[1]], [3, 4, C.brackets_es[2]], [5, 5, C.brackets_es[3]]].map(function (b) {
        var x0 = Pitch.diagram.XS[b[0]] - Pitch.diagram.NW / 2, x1 = Pitch.diagram.XS[b[1]] + Pitch.diagram.NW / 2;
        return U.el("div", { class: "bracket", text: b[2], style: "left:" + x0 + "px;width:" + (x1 - x0) + "px;top:" + (Pitch.diagram.Y1 + 100) + "px;opacity:0" }, root);
      });
      var cap = U.el("div", { class: "solution-caption", text: C.caption_es, style: "opacity:0" }, root);
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = U.lerp(0.25, 1, e); });
      tl.at(300, 4200, function (e) { d.setMorph(e); d.flow(1e9); }, { ease: "cubicInOut" });
      tl.at(0, LEN, function (e, u) { d.stream(u * LEN); });
      tl.at(1200, 800, function (e) { tag.style.opacity = e; });
      br.forEach(function (b, i) { tl.at(4200 + i * 500, 700, function (e) { b.style.opacity = e; }); });
      tl.at(7000, 1000, function (e) { cap.style.opacity = e; cap.style.transform = "translateY(" + (1 - e) * 20 + "px)"; });
      return { timeline: tl, destroy: function () { if (Pitch.shared.diagram === d && !d.svg.isConnected) Pitch.shared.diagram = null; } };
    },
  });
})();
