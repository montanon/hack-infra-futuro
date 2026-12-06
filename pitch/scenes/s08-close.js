/* Scene: close. Dominga is not alone: a skyline of piles, one sheet per year in the SEIA, for
   Dominga (D11, still open) and five EIAs that took 6,7 to 16,4 years from filing to verdict
   (P1-P5, the SEA's map service), next to the legal term (T1, ≈ 6 months: half a sheet). Then the
   closing line, which calls back to the opening, and the Territoria mark. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.close, C = N.copy_es;
  var LEN = 5200, BASE = 860, SH = 20, GAP = 6, PW = 168, STEP = 250, X0 = 210;

  Pitch.scene({
    id: "close",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [],
    transition: { in: "wipe" },
    mount: function (root) {
      var dom = Pitch.fig("D11");
      var piles = [{ years: 0.5, name: C.legal_es, kind: C.legal_kind_es, icon: "doc", cls: "blue", legal: true }]
        .concat(["P5", "P4", "P3", "P2"].map(function (id) { var f = Pitch.fig(id); return { years: f.value, name: f.name_es, kind: f.kind_es, icon: f.icon, cls: "muted" }; }))
        .concat([{ years: dom.value, name: "Dominga", kind: C.dominga_kind_es, icon: "mine", cls: "red", open: true }])
        .concat(["P1"].map(function (id) { var f = Pitch.fig(id); return { years: f.value, name: f.name_es, kind: f.kind_es, icon: f.icon, cls: "muted" }; }));

      var brand = Pitch.brand(root, "close-brand", "opacity:0");
      var main = U.el("div", { class: "close-main", html: C.main_es, style: "opacity:0" }, root);
      U.el("div", { class: "sky-base", style: "top:" + BASE + "px" }, root);

      var cols = piles.map(function (p, i) {
        var cx = X0 + i * STEP, n = p.legal ? 1 : Math.round(p.years);
        var sheets = U.range(n).map(function (k) {
          return U.el("i", { class: "sky-sheet " + p.cls + (p.legal ? " half" : ""), style: "left:" + (cx - PW / 2 + (U.rand(i * 31 + k) - 0.5) * 10) + "px;top:" + (BASE - (k + 1) * (SH + GAP)) + "px;width:" + PW + "px;opacity:0" }, root);
        });
        var topY = BASE - n * (SH + GAP);
        var head = U.el("div", { class: "sky-head " + p.cls, style: "left:" + (cx - 110) + "px;top:" + (topY - 104) + "px;opacity:0" }, root);
        Pitch.icon(head, p.icon, p.cls);
        var yrs = U.el("b", { text: "0" }, head);
        if (p.open) U.el("em", { class: "sky-open", text: C.open_es }, head);
        var lab = U.el("div", { class: "sky-label" + (p.legal ? " legal" : ""), style: "left:" + (cx - 115) + "px;top:" + (BASE + 14) + "px;opacity:0" }, root);
        U.el("b", { text: p.name }, lab);
        U.el("span", { text: p.kind }, lab);
        return { p: p, sheets: sheets, head: head, yrs: yrs, lab: lab };
      });
      var src = U.el("div", { class: "sky-src", style: "opacity:0", text: C.source_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      cols.forEach(function (c, i) {
        tl.at(i * 120, 400, function (e) { c.lab.style.opacity = e; });
        tl.at(200 + i * 120, 2200, function (e) {
          var k = c.sheets.length * e;
          c.sheets.forEach(function (s, j) { var on = U.clamp(k - j, 0, 1); s.style.opacity = on; s.style.transform = "translateY(" + (1 - on) * -24 + "px)"; });
          c.head.style.opacity = U.clamp(e * 4, 0, 1);
          c.head.style.transform = "translateY(" + (c.sheets.length - k) * (SH + GAP) + "px)";
          c.yrs.textContent = c.p.legal ? C.legal_val_es : U.dec(c.p.years * e, 1) + " " + C.years_es;
        }, { ease: "cubicOut" });
      });
      tl.at(2400, 900, function (e) { main.style.opacity = e; main.style.transform = "translateY(" + (1 - e) * 20 + "px)"; }, { ease: "cubicOut" });
      tl.at(3200, 800, function (e) { brand.style.opacity = e; brand.style.transform = "scale(" + U.lerp(0.9, 1, e) + ")"; }, { ease: "backOut" });
      tl.at(3600, 800, function (e) { src.style.opacity = e; });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
