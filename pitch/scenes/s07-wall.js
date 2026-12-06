/* Scene: the platform today, as a wall of real screenshots of the app (media/app/01..12.jpg,
   taken from the running app with the public SEIA data). Tiles open one by one and drift slowly;
   then a terminal card types the name and the scale of the data (A1: projects in the SEA's public
   map service). The live demo follows from this slide. Nothing here is mocked: every tile is a
   screenshot of the real app. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.demo, C = N.copy_es;
  var LEN = 9000, COLS = 4, ROWS = 3, W = 452, H = 254, GAP = 12;
  var X0 = (1920 - (COLS * W + (COLS - 1) * GAP)) / 2, Y0 = (1080 - (ROWS * H + (ROWS - 1) * GAP)) / 2 + 20;
  var ORDER = [5, 0, 10, 3, 8, 1, 6, 11, 2, 9, 4, 7]; // the order tiles open in, not left to right

  Pitch.scene({
    id: "demo",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      root.classList.add("wall-scene");
      var tiles = U.range(COLS * ROWS).map(function (i) {
        var t = U.el("div", { class: "wall-tile", style: "left:" + (X0 + (i % COLS) * (W + GAP)) + "px;top:" + (Y0 + Math.floor(i / COLS) * (H + GAP)) + "px;width:" + W + "px;height:" + H + "px;opacity:0" }, root);
        var img = U.el("img", { src: "media/app/" + (i < 9 ? "0" : "") + (i + 1) + ".jpg", alt: "" }, t);
        return { t: t, img: img, dx: (U.rand(i + 3) - 0.5) * 30, dy: (U.rand(i + 11) - 0.5) * 18 };
      });
      var term = U.el("div", { class: "wall-term", style: "opacity:0" }, root);
      U.el("span", { class: "wall-prompt", text: "❯" }, term);
      var typed = U.el("span", { class: "wall-typed" }, term);
      U.el("i", { class: "wall-caret" }, term);
      var stats = U.el("div", { class: "wall-stats", style: "opacity:0" }, root);
      var n = U.el("b", { text: "0" }, stats);
      U.el("span", { text: C.wall_stat_es }, stats);
      var live = U.el("div", { class: "wall-live", style: "opacity:0" }, root);
      U.el("i", {}, live);
      U.el("span", { text: C.live_es }, live);
      var a1 = Pitch.fig("A1");

      var tl = Pitch.timeline({ lengthMs: LEN });
      ORDER.forEach(function (k, j) {
        var x = tiles[k];
        tl.at(j * 190, 650, function (e) { x.t.style.opacity = e; x.t.style.transform = "scale(" + U.lerp(0.86, 1, e) + ")"; }, { ease: "backOut" });
      });
      tiles.forEach(function (x) {
        tl.at(0, LEN, function (e) { x.img.style.transform = "scale(" + U.lerp(1.04, 1.14, e) + ") translate(" + x.dx * e + "px," + x.dy * e + "px)"; }, { ease: "linear" });
      });
      tl.at(2600, 500, function (e) { term.style.opacity = e; term.style.transform = "translate(-50%,-50%) scale(" + U.lerp(0.9, 1, e) + ")"; }, { ease: "backOut" });
      tl.at(3000, 1300, function (e) { typed.textContent = C.wall_name_es.slice(0, Math.round(C.wall_name_es.length * e)); }, { ease: "linear" });
      tl.at(4500, 600, function (e) { stats.style.opacity = e; });
      tl.at(4600, 1400, function (e) { n.textContent = U.int(a1.value * e); }, { ease: "cubicOut" });
      tl.at(6200, 600, function (e) { live.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
