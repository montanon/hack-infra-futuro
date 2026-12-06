/* Deterministic timeline: every segment is a pure setter of its own progress, so seek(t) in
   any order gives the same picture. That is what makes screenshots, scrubbing and the
   frame-by-frame render of the flight possible. */
(function () {
  "use strict";
  Pitch.timeline = function (opts) {
    var length = opts.lengthMs;
    var segs = [], marks = {}, beats = [], on = {};
    var t = 0, playing = false, last = 0, raf = 0;

    function emit(name, arg) { (on[name] || []).forEach(function (fn) { fn(arg); }); }

    var tl = {
      get t() { return t; },
      get length() { return length; },
      get playing() { return playing; },
      /* at(startMs, durMs, fn(eased, u), {ease}) */
      at: function (start, dur, fn, o) {
        segs.push({ s: start, d: Math.max(dur, 1), fn: fn, ease: Pitch.util.ease((o && o.ease) || "linear"), u: null });
        return tl;
      },
      mark: function (id, ms) { marks[id] = ms; return tl; },
      markAt: function (id) { return marks[id]; },
      /* Times where playback pauses (the scene's beats, sorted). */
      setBeats: function (list) { beats = list.slice().sort(function (a, b) { return a - b; }); return tl; },
      beats: function () { return beats.slice(); },
      on: function (name, fn) { (on[name] = on[name] || []).push(fn); return tl; },
      seek: function (ms) {
        t = Pitch.util.clamp(ms, 0, length);
        segs.forEach(function (s) {
          var u = Pitch.util.clamp((t - s.s) / s.d, 0, 1);
          if (u !== s.u) { s.u = u; s.fn(s.ease(u), u); }
        });
        emit("tick", t);
        return tl;
      },
      play: function () {
        if (playing) return tl;
        playing = true;
        last = performance.now();
        raf = requestAnimationFrame(loop);
        return tl;
      },
      pause: function () {
        playing = false;
        cancelAnimationFrame(raf);
        return tl;
      },
      destroy: function () { tl.pause(); on = {}; segs = []; },
    };

    function loop(now) {
      if (!playing) return;
      /* The rAF timestamp can be earlier than the performance.now() taken in play(): a negative step
         moved t back below the beat it had just paused on, so every resume paused on it again. */
      var next = t + Math.max(0, Math.min(100, now - last)) * Pitch.speed;
      last = Math.max(last, now);
      var stop = beats.filter(function (b) { return b > t + 0.5 && b <= next + 0.5; })[0];  // +0.5: a frame ending a hair before the beat must still stop on it
      if (stop !== undefined) {
        tl.seek(stop);
        tl.pause();
        emit("beat", beats.indexOf(stop));
        return;
      }
      tl.seek(next);
      if (next >= length) { tl.pause(); emit("end"); return; }
      raf = requestAnimationFrame(loop);
    }
    return tl;
  };
})();
