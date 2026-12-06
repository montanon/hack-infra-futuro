/* Formatting, DOM and SVG helpers, easing, canvas sizing. */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg"; // XML namespace identifier, not a network request
  var nf = {};
  function num(digits) {
    return (nf[digits] = nf[digits] || new Intl.NumberFormat("es-CL", { minimumFractionDigits: digits, maximumFractionDigits: digits }));
  }
  var U = (Pitch.util = {});
  /* es-CL: 41.530 and 0,68 */
  U.int = function (n) { return num(0).format(Math.round(n)); };
  U.dec = function (n, d) { return num(d).format(n); };
  U.clamp = function (x, a, b) { return Math.min(b, Math.max(a, x)); };
  U.lerp = function (a, b, t) { return a + (b - a) * t; };
  U.range = function (n) { return Array.from({ length: n }, function (_, i) { return i; }); };
  /* Progress of u inside [a, b] (0..1, clamped): stagger several effects inside one segment. */
  U.sub = function (u, a, b) { return U.clamp((u - a) / (b - a), 0, 1); };
  U.ease = function (name) {
    var fn = d3["ease" + (name || "linear").replace(/^./, function (c) { return c.toUpperCase(); })];
    if (!fn) throw new Error("Easing desconocido: " + name);
    return fn;
  };
  U.el = function (tag, attrs, parent) {
    var e = document.createElement(tag);
    set(e, attrs);
    if (parent) parent.appendChild(e);
    return e;
  };
  U.svg = function (tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    set(e, attrs);
    if (parent) parent.appendChild(e);
    return e;
  };
  function set(e, attrs) {
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") e.textContent = attrs[k];
      else if (k === "html") e.innerHTML = attrs[k];
      else if (k === "style") e.style.cssText = attrs[k];
      else if (k === "class") e.setAttribute("class", attrs[k]);
      else e.setAttribute(k, attrs[k]);
    });
  }
  U.scale = function () { return Pitch.stageScale || 1; };
  /* Canvas that is 1920x1080 in stage coordinates and sharp at any stage scale. */
  U.canvas = function (parent, w, h) {
    var c = U.el("canvas", { style: "position:absolute;left:0;top:0;width:" + w + "px;height:" + h + "px" }, parent);
    c._w = w; c._h = h;
    U.sizeCanvas(c);
    return c;
  };
  U.sizeCanvas = function (c) {
    var r = Math.min(1.5, U.scale() * (window.devicePixelRatio || 1));
    c.width = Math.round(c._w * r);
    c.height = Math.round(c._h * r);
    c._r = r;
    return c.getContext("2d");
  };
  /* Rect of an element in stage coordinates (undoes the stage scale). */
  U.stageRect = function (node) {
    var s = Pitch.stage.getBoundingClientRect();
    var r = node.getBoundingClientRect();
    var k = U.scale();
    return { x: (r.left - s.left) / k, y: (r.top - s.top) / k, w: r.width / k, h: r.height / k };
  };
  /* Deterministic pseudo-random in [0, 1): same picture for the same seed on every seek. */
  U.rand = function (seed) {
    var x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
  };
  /* Text that counts from a to b as u goes 0..1. */
  U.count = function (node, a, b, u, fmt) {
    node.textContent = (fmt || U.int)(U.lerp(a, b, u));
  };
})();
