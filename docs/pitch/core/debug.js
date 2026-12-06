/* Debug and verification API (used by docs/pitch/tools only):
   Pitch.debug.seek("zoom", 8000) shows a scene at a time, paused, without transitions. */
(function () {
  "use strict";
  Pitch.debug.seek = function (id, ms) {
    var i = Pitch.list().map(function (d) { return d.id; }).indexOf(id);
    if (i < 0) throw new Error("Escena desconocida: " + id);
    var s = Pitch.current();
    if (!s || s.def.id !== id) {
      Pitch.go(i, undefined, true);
      s = Pitch.current();
    }
    Pitch.emit("start");
    return new Promise(function (resolve) {
      // go() may be mid-transition; wait until it settles, then show the exact frame
      setTimeout(function () {
        s = Pitch.current();
        s.tl.pause();
        s.tl.seek(ms);
        resolve(Pitch.state());
      }, 0);
    });
  };
  Pitch.debug.state = function () { return Pitch.state(); };
  Pitch.debug.scenes = function () { return Pitch.list().map(function (d) { return { id: d.id, slotMs: d.slotMs, beats: d.beats || [] }; }); };
})();
