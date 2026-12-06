/* Scene transitions. A transition is a function (fromRoot, toRoot, info) returning
   { lengthMs, ease, apply(e, u), cleanup() }. The controller drives apply() from a timeline,
   so transitions are seekable like everything else. Register more with Pitch.transition(). */
(function () {
  "use strict";
  Pitch.transition = function (name, fn) { Pitch.transitions[name] = fn; };

  function reset(nodes) {
    return function () {
      nodes.forEach(function (n) { n.style.cssText = ""; });
    };
  }

  function layer(from, to) {
    from.style.zIndex = 1;
    to.style.zIndex = 2;
  }

  Pitch.transition("fade", function (from, to) {
    layer(from, to);
    var ms = Pitch.motion.reduced ? 200 : 700;
    return {
      lengthMs: ms,
      ease: "cubicInOut",
      apply: function (e) { to.style.opacity = e; from.style.opacity = 1 - e; },
      cleanup: reset([from, to]),
    };
  });

  Pitch.transition("push", function (from, to) {
    layer(from, to);
    return {
      lengthMs: 800,
      ease: "cubicInOut",
      apply: function (e) {
        to.style.transform = "translateX(" + (1 - e) * Pitch.W + "px)";
        from.style.transform = "translateX(" + -e * Pitch.W * 0.4 + "px)";
        from.style.opacity = 1 - e * 0.6;
      },
      cleanup: reset([from, to]),
    };
  });

  Pitch.transition("wipe", function (from, to) {
    layer(from, to);
    return {
      lengthMs: 800,
      ease: "cubicInOut",
      apply: function (e) {
        var edge = e * 112 - 6;
        to.style.clipPath = "polygon(0 0, " + (edge + 6) + "% 0, " + edge + "% 100%, 0 100%)";
        to.style.webkitClipPath = to.style.clipPath;
      },
      cleanup: reset([from, to]),
    };
  });

  /* Circular reveal from a point of the stage; info.origin() gives [x, y] in stage pixels. */
  Pitch.transition("iris", function (from, to, info) {
    layer(from, to);
    var o = (info.origin && info.origin()) || [Pitch.W / 2, Pitch.H / 2];
    var rmax = Math.hypot(Math.max(o[0], Pitch.W - o[0]), Math.max(o[1], Pitch.H - o[1])) + 10;
    return {
      lengthMs: 1100,
      ease: "cubicInOut",
      apply: function (e) { to.style.clipPath = "circle(" + e * rmax + "px at " + o[0] + "px " + o[1] + "px)"; },
      cleanup: reset([from, to]),
    };
  });

  /* The shared diagram persists: the new scene adopts it, so there is nothing to animate. */
  Pitch.transition("morph", function (from, to) {
    layer(from, to);
    return { lengthMs: 1, apply: function () {}, cleanup: reset([from, to]) };
  });
})();
