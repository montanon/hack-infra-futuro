/* Viewport chrome: progress bar (one segment per scene, filling over its slot), counter,
   start hint, help overlay, hidden cursor when idle. Lives outside the stage. */
(function () {
  "use strict";
  var U = Pitch.util, bar, segs = [], counter, section, hint, help, idle = 0;
  /* The story's four parts, one chip per scene (notes.js `section_es`): problem, solution (with the demo), what sets us apart, what comes next. */
  var PARTS = { "El problema": ["1", "red"], "La solución": ["2", "green"], "Lo que nos diferencia": ["3", "blue"], "Qué sigue": ["4", "yellow"] };

  var HELP = [
    ["→  Espacio  Enter", "siguiente (avanza al próximo punto o escena)"],
    ["←  Retroceso", "anterior"],
    ["clic", "tercio izquierdo: anterior; resto: siguiente"],
    ["1 – 9  /  Inicio  /  Fin", "saltar a una escena"],
    ["P", "panel del presentador (notas y cronómetro)"],
    ["T", "reiniciar cronómetro"],
    ["F", "pantalla completa"],
    ["A", "avance automático"],
    ["B", "pantalla negra"],
    ["V", "vuelo en video (respaldo del mapa)"],
    ["?", "esta ayuda"],
  ];

  Pitch.on("ready", function () {
    var c = U.el("div", { id: "chrome", "data-ui": "" }, document.body);
    bar = U.el("div", { class: "progress" }, c);
    var total = Pitch.list().reduce(function (a, d) { return a + d.slotMs; }, 0);
    Pitch.list().forEach(function (d, i) {
      var s = U.el("div", { class: "seg", style: "flex:" + d.slotMs / total, title: d.title }, bar);
      U.el("i", {}, s);
      segs.push(s.firstChild);
      s.addEventListener("click", function (ev) { ev.stopPropagation(); Pitch.go(i, undefined, true); });
    });
    counter = U.el("div", { class: "pg-count" }, c);
    if (Pitch.brand) Pitch.brand(c, "chrome-brand");
    section = U.el("div", { class: "chrome-section" }, c);
    hint = U.el("div", { class: "hint", text: "Pulsa → o haz clic para comenzar · ? ayuda" }, c);
    help = U.el("div", { class: "help", style: "display:none" }, c);
    U.el("h2", { text: "Atajos" }, help);
    HELP.forEach(function (r) {
      var row = U.el("div", { class: "row" }, help);
      U.el("kbd", { text: r[0] }, row);
      U.el("span", { text: r[1] }, row);
    });
    if (Pitch.query.get("auto") === "1") hint.style.display = "none";
    update(Pitch.state());
  });

  function update(s) {
    if (!s || !segs.length) return;
    counter.textContent = s.index + 1 + " / " + s.total;
    var d = Pitch.list()[s.index], n = d && Pitch.data.notes.scenes[d.id], sec = n && n.section_es, part = sec && PARTS[sec];
    section.style.display = part ? "" : "none";
    if (part) { section.className = "chrome-section " + part[1]; section.innerHTML = "<b>" + part[0] + "</b>" + sec; }
    segs.forEach(function (el, i) {
      el.style.transform = "scaleX(" + (i < s.index ? 1 : i === s.index ? U.clamp(s.t / s.length, 0, 1) : 0) + ")";
    });
  }
  Pitch.on("scene", update);
  Pitch.on("beat", update);
  Pitch.on("tick", function (p) { update({ index: p.index, t: p.t, length: p.scene.tl.length, total: segs.length }); });
  Pitch.on("start", function () { if (hint) hint.style.display = "none"; });
  Pitch.on("help", function () { help.style.display = help.style.display === "none" ? "" : "none"; });
  Pitch.on("escape", function () { if (help) help.style.display = "none"; });

  document.addEventListener("mousemove", function () {
    document.body.classList.remove("idle");
    clearTimeout(idle);
    idle = setTimeout(function () { document.body.classList.add("idle"); }, 2000);
  });
})();
