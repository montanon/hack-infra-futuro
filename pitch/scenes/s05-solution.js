/* Scene: the solution, as before and after (hub diagram in the Oneleet style, Territoria in the
   middle). Left, "Hoy": three actor cards, each with its own version of the expediente, and red
   dashed lines crossing BEHIND the cards. Right: the same actors plus the agent around one
   Territoria card, grey dashed spokes behind. On the left, documents bounce along the red lines
   like a ping-pong. Third beat: the "Hoy" side gives way to the agent's
   steps (01..04), one click per step, in the same list style as the previous slide. A proposal, tagged so. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.solution, C = N.copy_es;
  var LEN = 18200, BEATS = [4200, 8400], ROW_AT = [9600, 11600, 13600, 15600];
  var LEFT = [[230, 380, "company", "blue"], [730, 380, "sea", "green"], [480, 760, "people", "yellow"]];
  var HUB = [1400, 590];
  var SAT = [[1130, 370, "company", "blue"], [1670, 370, "sea", "green"], [1130, 810, "people", "yellow"], [1670, 810, "agent", "red"]];

  function node(root, x, y, icon, cls, label, extra) {
    var n = U.el("div", { class: "node " + (extra || ""), style: "left:" + (x - 95) + "px;top:" + (y - 62) + "px;opacity:0" }, root);
    Pitch.icon(n, icon, cls);
    U.el("span", { text: label }, n);
    return n;
  }
  function fade(node, dy) { return function (e) { node.style.opacity = e; node.style.transform = "translateY(" + (1 - e) * (dy || 16) + "px)"; }; }

  Pitch.scene({
    id: "solution",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "plataforma", label: "Un solo expediente", atMs: BEATS[0] }, { id: "agente", label: "El agente", atMs: BEATS[1] }]
      .concat(ROW_AT.slice(1).map(function (t, i) { return { id: "check" + (i + 2), label: "Agente: paso " + (i + 2), atMs: t - 1200 }; })),
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px" }, root);
      U.el("div", { class: "split-line" }, root);
      var svg = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0" }, root);

      /* Before */
      var before = U.el("div", { class: "side", style: "left:0;top:0;width:960px;height:1080px" }, root);
      U.el("div", { class: "split-h red", text: C.before_es, style: "left:110px" }, before);
      var mess = [[0, 1, -70], [1, 0, 70], [1, 2, -60], [2, 1, 60], [2, 0, -60], [0, 2, 60]].map(function (p) {
        var a = LEFT[p[0]], b = LEFT[p[1]], mx = (a[0] + b[0]) / 2 + p[2], my = (a[1] + b[1]) / 2 + p[2];
        return U.svg("path", { d: "M" + a[0] + " " + a[1] + " Q" + mx + " " + my + " " + b[0] + " " + b[1], fill: "none", stroke: "var(--c-red)", "stroke-width": 3, "stroke-dasharray": "8 10", opacity: 0 }, svg);
      });
      var actorsL = LEFT.map(function (a, i) {
        var n = node(before, a[0], a[1], a[2], a[3], C.who_es[i]);
        U.el("em", { class: "ver", text: C.version_es.replace("{n}", i + 1) }, n);
        return n;
      });
      var capL = U.el("div", { class: "split-cap", text: C.before_cap_es, style: "left:110px;opacity:0" }, before);

      /* After */
      var hR = U.el("div", { class: "split-h green", text: C.after_es, style: "left:1010px;opacity:0" }, root);
      var spokes = SAT.map(function (s) { return U.svg("line", { x1: HUB[0], y1: HUB[1], x2: s[0], y2: s[1], stroke: "var(--c-dash)", "stroke-width": 3, "stroke-dasharray": "8 10", opacity: 0 }, svg); });
      var hub = U.el("div", { class: "node hub brand-hub", style: "left:" + (HUB[0] - 150) + "px;top:" + (HUB[1] - 75) + "px;opacity:0" }, root);
      Pitch.brand(hub);
      U.el("span", { text: C.shared_es }, hub);
      var sats = SAT.map(function (s, i) { return node(root, s[0], s[1], s[2], s[3], C.sat_es[i], i === 3 ? "agent-node" : ""); });

      /* The agent's steps replace "Hoy" */
      var steps = U.el("div", { class: "card nexts agent-steps", style: "opacity:0" }, root);
      var sh = U.el("div", { class: "nexts-h" }, steps);
      U.el("b", { text: C.agent_es }, sh);
      var rows = C.checks_es.map(function (t, i) {
        var r = U.el("div", { class: "nx" }, steps);
        U.el("code", { text: "0" + (i + 1) }, r);
        U.el("i", {}, r);
        U.el("span", { text: t }, r);
        return r;
      });
      var capR = U.el("div", { class: "split-cap green", text: C.after_cap_es, style: "left:1010px;opacity:0" }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; tag.style.opacity = e; before.firstChild.style.opacity = e; });
      actorsL.forEach(function (n, i) { tl.at(400 + i * 250, 500, fade(n), { ease: "cubicOut" }); });
      mess.forEach(function (p, i) { tl.at(1500 + i * 280, 500, function (e) { p.setAttribute("opacity", 0.7 * e); }); });
      tl.at(3300, 600, fade(capL));

      tl.at(BEATS[0] + 100, 500, fade(hR));
      tl.at(BEATS[0] + 300, 700, function (e) { hub.style.opacity = e; hub.style.transform = "scale(" + U.lerp(0.85, 1, e) + ")"; }, { ease: "backOut" });
      spokes.forEach(function (s, i) { tl.at(BEATS[0] + 900 + i * 200, 500, function (e) { s.setAttribute("opacity", e); }); });
      sats.forEach(function (n, i) { tl.at(BEATS[0] + 900 + i * 200, 500, fade(n), { ease: "cubicOut" }); });

      tl.at(BEATS[1] + 100, 600, function (e) {
        before.style.opacity = 1 - e;
        mess.forEach(function (p) { p.style.opacity = 1 - e; });
      });
      tl.at(BEATS[1] + 500, 600, fade(steps, 24), { ease: "cubicOut" });
      rows.forEach(function (r, i) { tl.at(ROW_AT[i], 400, function (e) { r.className = "nx" + (e > 0.5 ? " done" : ""); }); });
      tl.at(ROW_AT[3] + 900, 700, fade(capR));
      /* Ping-pong: documents keep bouncing along the red lines while the "Sin Territoria" side is
         on screen, also while the deck waits for a click (the timeline is paused then). */
      var layer = U.el("div", { class: "tokens" }, root);
      var balls = mess.map(function (pth, i) {
        return { p: pth, len: pth.getTotalLength(), off: i * 0.37, el: U.el("i", { class: "tok " + (i % 2 ? "obs" : "doc"), style: "opacity:0" }, layer) };
      });
      var raf = 0, PERIOD = 2400;
      function frame(now) {
        var side = before.style.opacity === "" ? 1 : parseFloat(before.style.opacity);
        balls.forEach(function (b) {
          var vis = Math.min(1, (parseFloat(b.p.getAttribute("opacity")) || 0) / 0.7) * side;
          var u = ((now / PERIOD + b.off) % 2 + 2) % 2, k = u < 1 ? u : 2 - u;
          var pt = b.p.getPointAtLength(b.len * (0.12 + 0.76 * (Pitch.motion.reduced ? 0.5 : k)));
          b.el.style.opacity = vis;
          b.el.style.transform = "translate(" + (pt.x - 14) + "px," + (pt.y - 16) + "px)";
        });
        raf = requestAnimationFrame(frame);
      }
      raf = requestAnimationFrame(frame);
      return { timeline: tl, destroy: function () { cancelAnimationFrame(raf); } };
    },
  });
})();
