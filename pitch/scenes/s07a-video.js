/* Scene: a screen recording of the real app (media/video/demo.mp4, 80 s, no sound), right after
   the wall. It replaces the live demo: the video starts when the slide opens and the presenter
   moves on whenever she is done talking, without waiting for the end. Playback speed comes from
   copy_es.rate (1 = normal). In the single-file build the video is inlined through Pitch.media. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.video, C = N.copy_es;
  var PATH = "media/video/demo.mp4";

  Pitch.scene({
    id: "video",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "fade" },
    mount: function (root) {
      var box = U.el("div", { class: "vid-box" }, root);
      var v = U.el("video", { class: "vid", src: (Pitch.media && Pitch.media[PATH]) || PATH, playsinline: "", preload: "auto" }, box);
      v.muted = true;
      v.playbackRate = C.rate || 1;
      var tag = U.el("div", { class: "vid-tag", text: C.tag_es }, root);
      var p = v.play();
      if (p && p.catch) p.catch(function () {});
      var tl = Pitch.timeline({ lengthMs: 600 });
      tl.at(0, 600, function (e) { tag.style.opacity = e; });
      return { timeline: tl, destroy: function () { v.pause(); v.removeAttribute("src"); v.load(); } };
    },
  });
})();
