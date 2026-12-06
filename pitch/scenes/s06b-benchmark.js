/* Scene: benchmark. How close to reality does the system answer? Real expedientes are replayed document by
   document through the SEIA kernel; one square is one real step of the case, green when the kernel accepts it,
   red when it does not (appeals and PAC requests we have not modelled yet). Numbers: content/benchmark.js (B1). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.benchmark, C = N.copy_es, B = Pitch.data.benchmark;
  var LEN = 15000, CW = 9, GAP = 2, ROW_Y = [250, 440, 630];
  var tot = B.cases.reduce(function (a, c) { a.ok += c.accepted; a.n += c.accepted + c.rejected; a.match += c.match ? 1 : 0; return a; }, { ok: 0, n: 0, match: 0 });
  function row(root, c, i) {
    var n = c.accepted + c.rejected, y = ROW_Y[i];
    var box = U.el("div", { class: "bm-row", style: "top:" + y + "px;opacity:0" }, root);
    var name = U.el("div", { class: "bm-name" }, box);
    U.el("b", { text: c.name_es }, name);
    U.el("span", { class: "note", text: "expediente " + c.id }, name);
    var svg = U.svg("svg", { width: n * (CW + GAP), height: 54, viewBox: "0 0 " + n * (CW + GAP) + " 54", style: "left:420px;top:0" }, box);
    var cells = U.range(n).map(function (k) {
      return U.svg("rect", { x: k * (CW + GAP), y: 0, width: CW, height: 54, rx: 2, fill: "var(--c-line)", opacity: 0.55 }, svg);
    });
    var pct = U.el("div", { class: "big bm-pct", text: "0 %" }, box);
    var end = U.el("div", { class: "bm-end " + (c.match ? "ok" : "no"), style: "opacity:0", html:
      C.final_es + " <b>" + c.final_es + "</b> · " + C.real_es + " <b>" + c.real_es + "</b> " + (c.match ? "✓" : "✗") }, box);
    return {
      show: function (e) { box.style.opacity = e; box.style.transform = "translateX(" + (1 - e) * -30 + "px)"; },
      fill: function (e) {
        var k = n * e;
        cells.forEach(function (r, j) {
          var on = U.clamp(k - j, 0, 1);
          r.setAttribute("fill", j < c.accepted ? "var(--c-green)" : "var(--c-red)");
          r.setAttribute("opacity", on > 0 ? 0.4 + 0.6 * on : 0.25);
        });
        pct.textContent = U.int(100 * Math.min(k, c.accepted) / n) + " %";
      },
      end: function (e) { end.style.opacity = e; },
    };
  }
  Pitch.scene({
    id: "benchmark",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var legend = U.el("div", { class: "bm-legend", html: '<i class="g"></i>' + C.ok_es + ' <i class="r"></i>' + C.no_es, style: "opacity:0" }, root);
      var rows = B.cases.map(function (c, i) { return row(root, c, i); });
      var sum = U.el("div", { class: "bm-sum", style: "opacity:0" }, root);
      var big = U.el("div", { class: "big green", text: "0" }, sum);
      U.el("div", { class: "bm-sum-text", html: C.sum_es.replace("{n}", U.int(tot.n)).replace("{pct}", U.int(100 * tot.ok / tot.n)) }, sum);
      var states = U.el("div", { class: "bm-sum bm-states", style: "opacity:0", html: C.states_es.replace("{m}", tot.match).replace("{k}", B.cases.length) }, root);
      var foot = U.el("div", { class: "note bm-foot", style: "opacity:0", text: C.foot_es }, root);
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 600, function (e) { title.style.opacity = e; legend.style.opacity = e; });
      rows.forEach(function (r, i) {
        var t0 = 600 + i * 2800;
        tl.at(t0, 500, r.show, { ease: "cubicOut" });
        tl.at(t0 + 400, 1700, r.fill, { ease: "cubicInOut" });
        tl.at(t0 + 2100, 500, r.end);
      });
      tl.at(9200, 700, function (e) { sum.style.opacity = e; sum.style.transform = "translateY(" + (1 - e) * 20 + "px)"; }, { ease: "cubicOut" });
      tl.at(9400, 1800, function (e) { big.textContent = U.int(tot.ok * e); }, { ease: "cubicOut" });
      tl.at(11400, 700, function (e) { states.style.opacity = e; });
      tl.at(12600, 800, function (e) { foot.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
