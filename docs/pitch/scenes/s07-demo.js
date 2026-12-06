/* Scene 7: the platform today. Plays the recorded clips listed in demos/manifest.js (written by
   tools/record-demos.mjs), one beat per clip, caption from the manifest. Only clips that exist
   are shown, and nothing here is mocked: with no clip the scene is skipped. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.demo, C = N.copy_es;
  var clips = (Pitch.demos && Pitch.demos.scenes) || [];
  var starts = [], total = 0;
  clips.forEach(function (c) { starts.push(total); total += Math.round((c.seconds || 8) * 1000); });

  Pitch.scene({
    id: "demo",
    title: N.title_es,
    slotMs: N.slotMs,
    available: function () { return clips.length > 0; },
    beats: clips.slice(1).map(function (c, i) { return { id: c.id, label: c.title_es, atMs: starts[i + 1] }; }),
    transition: { in: "fade" },
    mount: function (root) {
      U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var frame = U.el("div", { class: "demo-frame" }, root);
      var items = U.el("div", { class: "demo-list" }, root);
      var vids = clips.map(function (c) {
        var v = U.el("video", { muted: "", playsinline: "", preload: "auto", poster: c.poster || "" }, frame);
        v.muted = true;
        ["webm", "mp4"].forEach(function (ext) { U.el("source", { src: "demos/" + c.clip + "." + ext, type: "video/" + ext }, v); });
        v.addEventListener("error", function () { v.classList.add("failed"); }, true);
        return v;
      });
      var tag = U.el("span", { class: "tag green demo-tag", text: C.live_es }, root);
      var li = clips.map(function (c) {
        var it = U.el("div", { class: "demo-item" }, items);
        U.el("b", { text: c.title_es }, it);
        U.el("span", { class: "note", text: c.caption_es }, it);
        return it;
      });
      var tl = Pitch.timeline({ lengthMs: total });
      var current = -1;
      function show(i) {
        if (i === current) return;
        current = i;
        vids.forEach(function (v, k) { v.style.opacity = k === i ? 1 : 0; if (k !== i) v.pause(); });
        li.forEach(function (it, k) { it.className = "demo-item" + (k === i ? " on" : ""); });
      }
      clips.forEach(function (c, i) {
        var dur = Math.round((c.seconds || 8) * 1000);
        tl.at(starts[i], dur, function (e, u) {
          if (u > 0 || i === 0) show(i);
          var v = vids[i];
          if (!v.duration || v.classList.contains("failed")) return;
          var want = Math.min(v.duration, u * dur / 1000);
          if (!tl.playing || Math.abs(v.currentTime - want) > 0.35) v.currentTime = want;
          if (tl.playing && u > 0 && u < 1 && v.paused) v.play().catch(function () {});
        });
      });
      function stop() { vids.forEach(function (v) { v.pause(); }); }
      tl.on("beat", stop); tl.on("end", stop);
      tl.on("tick", function () { if (!tl.playing) stop(); });
      tl.seek(0); show(0);
      return { timeline: tl, destroy: stop };
    },
  });
})();
