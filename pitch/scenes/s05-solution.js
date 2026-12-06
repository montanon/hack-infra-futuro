/* Scene: the solution, as before and after. Left, "Hoy": three actors each with their own copy of
   the expediente and arrows crossing back and forth. Right, "Con la plataforma": the same three
   actors around one shared screen, and an agent that checks the expediente before it is filed
   (four checks tick in). Three beats: problem, shared expediente, agent. A proposal, tagged so. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.solution, C = N.copy_es;
  var LEN = 15000, BEATS = [4200, 8400];
  var LEFT = [[260, 330, "company", "blue"], [700, 330, "sea", "green"], [480, 700, "people", "yellow"]];
  var RIGHT = [[1090, 330], [1380, 330], [1235, 800]], HUB = [1235, 560];

  Pitch.scene({
    id: "solution",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "plataforma", label: "Un solo expediente", atMs: BEATS[0] }, { id: "agente", label: "El agente", atMs: BEATS[1] }],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px" }, root);
      U.el("div", { class: "split-line" }, root);

      /* Before */
      var hL = U.el("div", { class: "split-h red", text: C.before_es, style: "left:110px;opacity:0" }, root);
      var svg = U.svg("svg", { width: 960, height: 1080, viewBox: "0 0 960 1080", style: "left:0;top:0" }, root);
      var mess = [];
      [[0, 1], [1, 2], [2, 0], [1, 0], [0, 2], [2, 1]].forEach(function (p, i) {
        var a = LEFT[p[0]], b = LEFT[p[1]], bend = i % 2 ? 60 : -60;
        var mx = (a[0] + b[0]) / 2 + bend, my = (a[1] + b[1]) / 2 + bend;
        var path = U.svg("path", { d: "M" + a[0] + " " + (a[1] + 20) + " Q" + mx + " " + my + " " + b[0] + " " + (b[1] + 20), fill: "none", stroke: "var(--c-red)", "stroke-width": 3, "stroke-dasharray": "900", "stroke-dashoffset": 900, opacity: 0.55 }, svg);
        mess.push(path);
      });
      var before = LEFT.map(function (a, i) {
        var n = U.el("div", { class: "actor small", style: "left:" + (a[0] - 95) + "px;top:" + (a[1] - 70) + "px;opacity:0" }, root);
        Pitch.icon(n, a[2], a[3]);
        U.el("span", { text: C.who_es[i] }, n);
        var copy = Pitch.icon(root, "doc", a[3] + " copy", "left:" + (a[0] + 40) + "px;top:" + (a[1] - 80) + "px;opacity:0");
        U.el("em", { text: "v" + (i + 1) }, copy);
        return [n, copy];
      });
      var capL = U.el("div", { class: "split-cap", text: C.before_cap_es, style: "left:110px;opacity:0" }, root);

      /* After */
      var hR = U.el("div", { class: "split-h green", text: C.after_es, style: "left:1010px;opacity:0" }, root);
      var screen = U.el("div", { class: "shared", style: "opacity:0" }, root);
      Pitch.icon(screen, "doc", "blue");
      U.el("b", { text: C.shared_es }, screen);
      var after = RIGHT.map(function (p, i) {
        var n = U.el("div", { class: "actor small", style: "left:" + (p[0] - 95) + "px;top:" + (p[1] - 70) + "px;opacity:0" }, root);
        Pitch.icon(n, LEFT[i][2], LEFT[i][3]);
        U.el("span", { text: C.who_es[i] }, n);
        return n;
      });
      var links = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0" }, root);
      var spokes = RIGHT.map(function (p) { return U.svg("line", { x1: p[0], y1: p[1], x2: HUB[0], y2: HUB[1], stroke: "var(--c-green)", "stroke-width": 4, "stroke-dasharray": "400", "stroke-dashoffset": 400 }, links); });
      var agent = U.el("div", { class: "card agent", style: "opacity:0" }, root);
      var ah = U.el("div", { class: "agent-h" }, agent);
      Pitch.icon(ah, "agent", "green");
      U.el("b", { text: C.agent_es }, ah);
      var checks = C.checks_es.map(function (t) {
        var r = U.el("div", { class: "agent-c", style: "opacity:0" }, agent);
        Pitch.icon(r, "check", "green");
        U.el("span", { text: t }, r);
        return r;
      });
      var capR = U.el("div", { class: "split-cap green", text: C.after_cap_es, style: "left:1010px;opacity:0" }, root);

      function fade(node, dy) { return function (e) { node.style.opacity = e; node.style.transform = "translateY(" + (1 - e) * (dy || 16) + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; tag.style.opacity = e; });
      tl.at(200, 500, fade(hL));
      before.forEach(function (b, i) { tl.at(500 + i * 250, 500, fade(b[0]), { ease: "cubicOut" }); tl.at(1100 + i * 250, 500, fade(b[1]), { ease: "backOut" }); });
      mess.forEach(function (p, i) { tl.at(1800 + i * 300, 900, function (e) { p.setAttribute("stroke-dashoffset", 900 * (1 - e)); }); });
      tl.at(3400, 600, fade(capL));

      tl.at(BEATS[0] + 100, 500, fade(hR));
      tl.at(BEATS[0] + 300, 700, function (e) { screen.style.opacity = e; screen.style.transform = "scale(" + U.lerp(0.85, 1, e) + ")"; }, { ease: "backOut" });
      after.forEach(function (n, i) { tl.at(BEATS[0] + 700 + i * 250, 500, fade(n), { ease: "cubicOut" }); });
      spokes.forEach(function (s, i) { tl.at(BEATS[0] + 1300 + i * 250, 700, function (e) { s.setAttribute("stroke-dashoffset", 400 * (1 - e)); }); });

      tl.at(BEATS[1] + 100, 600, fade(agent, 24), { ease: "cubicOut" });
      checks.forEach(function (c, i) { tl.at(BEATS[1] + 800 + i * 600, 400, function (e) { c.style.opacity = e; c.style.transform = "translateX(" + (1 - e) * 16 + "px)"; }, { ease: "cubicOut" }); });
      tl.at(BEATS[1] + 3600, 700, fade(capR));
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
