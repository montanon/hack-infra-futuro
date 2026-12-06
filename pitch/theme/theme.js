/* Theme entry point. Everything that needs a colour or font from JS asks here, so canvas
   and SVG code share the values of tokens.css. Replace this folder to change identity. */
(function () {
  "use strict";
  var cache = {};
  Pitch.theme = {
    name: "provisional",
    logo: { src: "theme/logo.svg", text: "Pitch SEIA" },
    token: function (name) {
      var key = name.indexOf("--") === 0 ? name : "--" + name;
      if (!cache[key]) cache[key] = getComputedStyle(document.documentElement).getPropertyValue(key).trim();
      return cache[key];
    },
    refresh: function () { cache = {}; },
  };
})();
