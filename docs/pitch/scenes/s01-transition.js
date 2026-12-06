/* Transition 1 -> 2, "iris-pages": the marker the flight ends on opens like an iris onto the
   next slide while 13 expediente pages (one per year since the 2013 filing) burst out of it and
   fall onto the 13 anniversary nodes of the timeline, where the real nodes take over. */
(function () {
  "use strict";
  var U = Pitch.util;
  var LEN = 2200, PAGES = 13;

  Pitch.transition("iris-pages", function (from, to) {
    from.style.zIndex = 1; to.style.zIndex = 2;
    var o = (Pitch.shared.markerXY && Pitch.shared.markerXY()) || [Pitch.W / 2, Pitch.H / 2];
    var rmax = Math.hypot(Math.max(o[0], Pitch.W - o[0]), Math.max(o[1], Pitch.H - o[1])) + 10;
    var targets = Array.prototype.slice.call(to.querySelectorAll("[data-landing]")).slice(0, PAGES).map(function (n) {
      var r = U.stageRect(n);
      return [r.x + r.w / 2, r.y + r.h / 2];
    });
    var layer = U.el("div", { class: "pages-layer" }, Pitch.stage);
    var pages = targets.map(function (t, i) {
      var p = U.el("div", { class: "page flying", text: String(i + 1) }, layer);
      return { el: p, t: t, delay: 0.1 + i * 0.035, up: 140 + U.rand(i) * 160, spin: (U.rand(i + 50) - 0.5) * 120, dx: (U.rand(i + 90) - 0.5) * 160 };
    });
    return {
      lengthMs: LEN,
      ease: "linear",
      apply: function (e) {
        var iris = d3.easeCubicInOut(U.sub(e, 0.12, 0.62));
        to.style.clipPath = "circle(" + iris * rmax + "px at " + o[0] + "px " + o[1] + "px)";
        from.style.opacity = 1 - U.sub(e, 0.55, 0.9);
        pages.forEach(function (p) {
          var s = U.sub(e, p.delay, p.delay + 0.5), q = d3.easeCubicIn(s);
          var x = U.lerp(o[0], p.t[0], d3.easeCubicOut(s)) + p.dx * Math.sin(Math.PI * s);
          var y = U.lerp(o[1], p.t[1], q) - p.up * 4 * s * (1 - s);
          var rot = p.spin * (1 - d3.easeCubicOut(s)), sc = U.lerp(0.2, 1, d3.easeBackOut(Math.min(1, s * 2)));
          p.el.style.opacity = s <= 0 ? 0 : 1 - U.sub(e, 0.93, 1);
          p.el.style.transform = "translate(" + (x - 21) + "px," + (y - 27) + "px) rotate(" + rot + "deg) scale(" + sc + ")";
        });
      },
      cleanup: function () { layer.remove(); from.style.cssText = ""; to.style.cssText = ""; },
    };
  });
})();
