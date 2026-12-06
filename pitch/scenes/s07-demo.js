/* Scene 7: the platform today. Plays the recorded clips listed in demos/manifest.js (written by
   tools/record-demos.mjs), one beat per clip, caption from the manifest. Only clips that exist
   are shown, and nothing here is mocked: with no clip the scene shows a placeholder that says where the
   clips go (C.slots_es), so the slot is never skipped by accident. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.demo, C = N.copy_es;
  var clips = (Pitch.demos && Pitch.demos.scenes) || [];
  var starts = [], total = 0;
  clips.forEach(function (c) { starts.push(total); total += Math.round((c.seconds || 8) * 1000); });

  function placeholder(root) {
    var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.ph_sub_es + "</small>" }, root);
    U.el("span", { class: "tag yellow demo-tag", text: C.ph_tag_es }, root);
    var frames = C.slots_es.map(function (s, i) {
      var f = U.el("div", { class: "ph-frame", style: "left:" + (110 + (i % 2) * 880) + "px;top:" + (210 + Math.floor(i / 2) * 330) + "px;opacity:0" }, root);
      U.el("div", { class: "ph-play" }, f);
      U.el("b", { text: (i + 1) + ". " + s.name }, f);
      U.el("span", { class: "note", text: s.what }, f);
      U.el("code", { text: "pitch/demos/clips/" + s.file + ".mp4" }, f);
      return f;
    });
    var where = U.el("div", { class: "ph-where", style: "opacity:0", html: C.ph_where_es }, root);
    var tl = Pitch.timeline({ lengthMs: 6000 });
    tl.at(0, 500, function (e) { title.style.opacity = e; });
    frames.forEach(function (f, i) {
      tl.at(300 + i * 450, 600, function (e) { f.style.opacity = e; f.style.transform = "scale(" + U.lerp(0.96, 1, e) + ")"; }, { ease: "cubicOut" });
    });
    tl.at(2600, 700, function (e) { where.style.opacity = e; });
    return { timeline: tl, destroy: function () {} };
  }
  Pitch.scene({
    id: "demo",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: clips.slice(1).map(function (c, i) { return { id: c.id, label: c.title_es, atMs: starts[i + 1] }; }),
    transition: { in: "fade" },
    mount: function (root) {
      if (!clips.length) return placeholder(root);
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
