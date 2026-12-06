/* Motion preferences and playback speed from the URL: ?motion=reduced|full, ?speed=N. */
(function () {
  "use strict";
  var q = new URLSearchParams(location.search);
  var os = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var forced = q.get("motion");
  Pitch.motion = {
    reduced: forced === "reduced" || (forced !== "full" && os),
  };
  Pitch.speed = Math.max(0.1, parseFloat(q.get("speed")) || 1);
  Pitch.query = q;
})();
