/* The SEIA process diagram shared by scenes 4 and 5 (same SVG nodes: scene 5 adopts it, so the
   problem layout morphs into the solution layout without a cut). All state is a pure setter:
   setMorph(e), flow(ms), stream(ms), chips(e), reveal(e). */
(function () {
  "use strict";
  var U = Pitch.util;
  var XS = [200, 505, 810, 1115, 1420, 1725];
  var LABELS = ["DIA / EIA", "ICSARA", "Adenda", "ICE", "RCA", "Recursos"];
  var Y0 = 480, Y1 = 600, NW = 250, NH = 92;

  function tokenPaths() {
    var paths = [];
    for (var i = 0; i < 3; i++) { // tokens that get through, after one extra round
      var s = 400 + i * 420;
      paths.push([[s, 200, Y0], [s + 900, 505, Y0], [s + 1400, 505, Y0], [s + 2200, 810, Y0], [s + 2500, 810, Y0], [s + 3100, 657, Y0 + 118],
        [s + 3700, 505, Y0], [s + 4200, 505, Y0], [s + 5000, 810, Y0], [s + 5800, 1115, Y0], [s + 6500, 1420, Y0], [s + 7200, 1725, Y0]]);
    }
    for (var j = 0; j < 13; j++) { // tokens that pile up above ICSARA
      var t = 1600 + j * 380, x = 445 + (j % 4) * 40, y = Y0 - 80 - Math.floor(j / 4) * 46;
      paths.push([[t, 200, Y0], [t + 1000, x, y]]);
    }
    return paths;
  }

  function at(path, ms) {
    if (ms < path[0][0]) return null;
    for (var i = 1; i < path.length; i++) {
      if (ms <= path[i][0]) {
        var a = path[i - 1], b = path[i], k = d3.easeCubicInOut(U.sub(ms, a[0], b[0]));
        return [U.lerp(a[1], b[1], k), U.lerp(a[2], b[2], k)];
      }
    }
    var l = path[path.length - 1];
    return [l[1], l[2]];
  }

  function token(parent) {
    var g = U.svg("g", { opacity: 0 }, parent);
    U.svg("rect", { x: -13, y: -17, width: 26, height: 34, rx: 3, fill: "var(--c-fg)" }, g);
    U.svg("path", { d: "M-7 -7H7M-7 0H7M-7 7H3", stroke: "var(--c-line)", "stroke-width": 2.5 }, g);
    return g;
  }

  Pitch.diagram = {
    create: function (parent, copy) {
      var svg = U.svg("svg", { width: 1920, height: 1080, viewBox: "0 0 1920 1080", style: "left:0;top:0;pointer-events:none" }, parent);
      var defs = U.svg("defs", {}, svg);
      var mk = U.svg("marker", { id: "arrow", viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, defs);
      U.svg("path", { d: "M0 0L10 5L0 10z", fill: "var(--c-muted)" }, mk);
      var edges = XS.slice(1).map(function (x, i) {
        return U.svg("line", { stroke: "var(--c-muted)", "stroke-width": 4, "marker-end": "url(#arrow)" }, svg);
      });
      var loop = U.svg("path", { fill: "none", stroke: "var(--c-red)", "stroke-width": 4, "stroke-dasharray": "10 8", "marker-end": "url(#arrow)" }, svg);
      var loopLabel = U.svg("text", { x: 657, y: Y0 + 160, "text-anchor": "middle", "font-size": 28, fill: "var(--c-red)", text: copy.loop_es }, svg);
      loopLabel.style.fill = "var(--c-red)";
      var rail = U.svg("line", { stroke: "var(--c-line)", "stroke-width": 3, "stroke-dasharray": "2 10", "stroke-linecap": "round", opacity: 0 }, svg);
      var tokLayer = U.svg("g", {}, svg); // under the nodes: tokens slide behind their labels
      var nodes = LABELS.map(function (lab, i) {
        var g = U.svg("g", { opacity: 0 }, svg);
        U.svg("rect", { x: -NW / 2, y: -NH / 2, width: NW, height: NH, rx: 16, fill: "var(--c-surface)", stroke: i === 1 || i === 2 ? "var(--c-red)" : "var(--c-blue)", "stroke-width": 3 }, g);
        U.svg("text", { x: 0, y: 11, "text-anchor": "middle", "font-size": 34, "font-weight": 700, text: lab }, g);
        return g;
      });
      var chipEls = copy.chips_es.map(function (txt, i) {
        var g = U.svg("g", { opacity: 0 }, svg);
        U.svg("rect", { x: -131, y: -128, width: 262, height: 128, rx: 14, fill: "var(--c-surface)", stroke: "var(--c-yellow)", "stroke-width": 3 }, g);
        var fo = U.svg("foreignObject", { x: -131, y: -128, width: 262, height: 128 }, g);
        var div = document.createElement("div");
        div.className = "chip-text";
        div.textContent = txt;
        fo.appendChild(div);
        U.svg("line", { x1: 0, y1: 0, x2: 0, y2: 38, stroke: "var(--c-yellow)", "stroke-width": 3 }, g);
        return g;
      });
      var toks = tokenPaths().map(function (p) { return { path: p, el: token(tokLayer) }; });
      var stream = U.range(10).map(function () { return token(tokLayer); });
      var state = { e: 0 };

      function y() { return U.lerp(Y0, Y1, state.e); }
      var api = {
        svg: svg,
        setMorph: function (e) {
          state.e = e;
          var yy = y();
          nodes.forEach(function (g, i) { g.setAttribute("transform", "translate(" + XS[i] + "," + yy + ")"); });
          edges.forEach(function (l, i) {
            l.setAttribute("x1", XS[i] + NW / 2 + 6); l.setAttribute("x2", XS[i + 1] - NW / 2 - 10);
            l.setAttribute("y1", yy); l.setAttribute("y2", yy);
          });
          var dr = 80 * (1 - e), by = yy + NH / 2;
          loop.setAttribute("d", "M" + (XS[2] - 40) + "," + by + " C" + (XS[2] - 40) + "," + (by + dr * 1.3) + " " + (XS[1] + 40) + "," + (by + dr * 1.3) + " " + (XS[1] + 40) + "," + (by + 8));
          rail.setAttribute("x1", XS[0] - NW / 2); rail.setAttribute("x2", XS[5] + NW / 2);
          rail.setAttribute("y1", yy + NH / 2 + 34); rail.setAttribute("y2", yy + NH / 2 + 34);
          rail.setAttribute("opacity", U.sub(e, 0.45, 1));
          loop.setAttribute("opacity", 1 - U.sub(e, 0, 0.5));
          loopLabel.setAttribute("opacity", 1 - U.sub(e, 0, 0.4));
          loopLabel.setAttribute("y", Y0 + 160);
          chipEls.forEach(function (g, i) {
            var c = d3.easeBackOut(U.sub(e, 0.3 + i * 0.08, 0.6 + i * 0.08));
            g.setAttribute("opacity", c > 0 ? 1 : 0);
            g.setAttribute("transform", "translate(" + XS[i] + "," + (yy - NH / 2 - 40) + ") scale(" + c + ")");
          });
        },
        reveal: function (e) {
          nodes.forEach(function (g, i) { g.setAttribute("opacity", U.sub(e, i * 0.12, 0.3 + i * 0.12)); });
          edges.forEach(function (l, i) { l.setAttribute("opacity", U.sub(e, 0.1 + i * 0.12, 0.35 + i * 0.12)); });
        },
        flow: function (ms) {
          var out = 1 - U.sub(state.e, 0, 0.35);
          toks.forEach(function (t) {
            var p = at(t.path, ms);
            t.el.setAttribute("opacity", p ? out : 0);
            if (p) t.el.setAttribute("transform", "translate(" + p[0] + "," + p[1] + ")");
          });
        },
        /* Solution mode: an even stream along the straight route. */
        stream: function (ms) {
          var yy = y(), a = U.sub(state.e, 0.45, 1);
          stream.forEach(function (g, i) {
            var f = ((ms / 7000 + i / stream.length) % 1) * (XS.length - 1), k = Math.min(XS.length - 2, Math.floor(f));
            g.setAttribute("opacity", a * Math.min(1, f * 3, (XS.length - 1 - f) * 3));
            g.setAttribute("transform", "translate(" + U.lerp(XS[k], XS[k + 1], f - k) + "," + (yy + NH / 2 + 34) + ")");
          });
        },
        nodeBox: function (i) { return { x: XS[i], y: y(), w: NW, h: NH }; },
        destroy: function () { svg.remove(); },
      };
      api.setMorph(0); api.reveal(0); api.flow(0); api.stream(0);
      return api;
    },
    Y0: Y0, Y1: Y1, XS: XS, NW: NW, NH: NH,
  };
})();
