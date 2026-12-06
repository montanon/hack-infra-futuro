/* Namespace, scene registry and tiny event bus. Classic scripts only (index.html must work
   from file://), so every file is an IIFE that hangs its API on window.Pitch. */
(function () {
  "use strict";
  var handlers = {};
  var Pitch = (window.Pitch = {
    version: 1,
    W: 1920,
    H: 1080,
    data: {},
    geo: {},
    demos: null,
    scenes: [],
    transitions: {},
    debug: {},
    shared: {},
  });

  /* Pitch.scene(def): register a scene. See README.md, "Añadir una escena". */
  Pitch.scene = function (def) {
    Pitch.scenes.push(def);
    return def;
  };

  Pitch.on = function (name, fn) {
    (handlers[name] = handlers[name] || []).push(fn);
  };
  Pitch.emit = function (name, payload) {
    (handlers[name] || []).forEach(function (fn) { fn(payload); });
  };

  /* Figures are keyed by the IDs of docs/pitch/sources.md. Scenes never hold numbers as literals. */
  Pitch.fig = function (id) {
    var f = Pitch.data.figures && Pitch.data.figures[id];
    if (!f) throw new Error("Cifra desconocida: " + id);
    return f;
  };
})();
