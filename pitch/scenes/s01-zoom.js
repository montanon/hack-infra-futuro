/* Scene 1: from the world to Dominga. Canvas globe (s01-globe.js); if canvas or data fail, or
   with ?flight=video or key V, it shows the pre-rendered flight video instead (tools/render-flight.mjs). */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.zoom, COPY = N.copy_es;
  var FLIGHT_MS = 4300; // faster opening (Trini, 2026-12-06): the globe reads u, so only the duration changes

  Pitch.scene({
    id: "zoom",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var globe = null, video = null, dead = false, tl = Pitch.timeline({ lengthMs: FLIGHT_MS });
      var lower = U.el("div", { class: "lower" }, root);
      U.el("div", { class: "lower-kicker", text: COPY.kicker_es }, lower);
      U.el("div", { class: "lower-name", text: Pitch.fig("G4").label_es }, lower);
      U.el("div", { class: "lower-place", text: COPY.place_es }, lower);
      U.el("div", { class: "src", text: COPY.source_es }, lower);

      function useGlobe() {
        try { globe = Pitch.globe(root); root.insertBefore(globe.canvas, root.firstChild); } catch (err) { console.warn("globo no disponible, uso el video", err.message); globe = null; useVideo(); }
      }
      function useVideo() {
        if (video) return;
        video = U.el("video", { src: "demos/clips/flight.mp4", muted: "", playsinline: "", preload: "auto", style: "left:0;top:0;width:1920px;height:1080px;background:var(--c-black)" }, root);
        video.muted = true;
        root.insertBefore(video, root.firstChild);
        video.addEventListener("error", function () { video.remove(); video = null; if (!globe) useGlobe(); });
        if (globe) { globe.destroy(); globe = null; }
        tl.seek(tl.t);
      }

      tl.at(0, FLIGHT_MS, function (e, u) {
        if (globe) globe.render(u);
        else if (video && video.duration) video.currentTime = u * video.duration;
      });
      tl.at(3500, 600, function (e) {
        lower.style.opacity = e;
        lower.style.transform = "translateY(" + (1 - e) * 30 + "px)";
      }, { ease: "cubicOut" });

      if (Pitch.query.get("flight") === "video") useVideo(); else useGlobe();
      Pitch.on("flight", function () { if (dead) return; if (video) { video.remove(); video = null; useGlobe(); } else useVideo(); tl.seek(tl.t); });
      Pitch.shared.markerXY = function () { return globe ? globe.markerXY() : [Pitch.W / 2, Pitch.H / 2]; };
      return {
        timeline: tl,
        resize: function () { if (globe) { globe.resize(); tl.seek(tl.t); } },
        destroy: function () { dead = true; if (globe) globe.destroy(); },
      };
    },
  });
})();
