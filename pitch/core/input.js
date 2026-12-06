/* Keyboard, pointer and touch navigation. Keys are listed in the help overlay (key ?). */
(function () {
  "use strict";
  var keys = {
    ArrowRight: "next", " ": "next", PageDown: "next", Enter: "next",
    ArrowLeft: "prev", PageUp: "prev", Backspace: "prev",
  };

  function toggleFullscreen() {
    if (document.fullscreenElement) document.exitFullscreen();
    else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen();
  }

  document.addEventListener("keydown", function (ev) {
    if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
    var k = ev.key, a = keys[k];
    if (a === "next") Pitch.next();
    else if (a === "prev") Pitch.prev();
    else if (k === "Home") Pitch.go(0, undefined, true);
    else if (k === "End") Pitch.go(Pitch.list().length - 1, "end", true);
    else if (/^[1-9]$/.test(k)) Pitch.go(+k - 1, undefined, true);
    else if (k === "f" || k === "F") toggleFullscreen();
    else if (k === "a" || k === "A") Pitch.emit("auto", Pitch.setAuto());
    else if (k === "p" || k === "P") Pitch.emit("presenter");
    else if (k === "t" || k === "T") Pitch.emit("timer-reset");
    else if (k === "b" || k === "B") document.body.classList.toggle("blackout");
    else if (k === "v" || k === "V") Pitch.emit("flight");
    else if (k === "?" || k === "h" || k === "H") Pitch.emit("help");
    else if (k === "Escape") Pitch.emit("escape");
    else return;
    ev.preventDefault();
  });

  /* Click: left third = previous, the rest = next. Controls and links are left alone. */
  document.addEventListener("click", function (ev) {
    if (ev.target.closest("[data-ui], a, button, video[controls], input, select")) return;
    if (ev.clientX < window.innerWidth / 3) Pitch.prev();
    else Pitch.next();
  });

  var x0 = null;
  document.addEventListener("touchstart", function (ev) { x0 = ev.changedTouches[0].clientX; }, { passive: true });
  document.addEventListener("touchend", function (ev) {
    if (x0 === null) return;
    var dx = ev.changedTouches[0].clientX - x0;
    x0 = null;
    if (Math.abs(dx) > 50) { if (dx < 0) Pitch.next(); else Pitch.prev(); }
  }, { passive: true });
})();
