/* Scene 2: Dominga, 13 years in the SEIA. A pile of 13 sheets (one per year since the 2013
   filing) builds up while the years count; the expediente beside it gets stamped, one decision at a
   time (rejected, approved, rejected again, in dispute), one click per stamp so the presenter
   can say each year. Two icon facts: citizens' observations
   and state agencies. The 13 sheets are the landing points of the "iris-pages" transition. */
(function () {
  "use strict";
  var U = Pitch.util;
  var D = Pitch.data.dominga, N = Pitch.data.notes.scenes.dominga, C = N.copy_es;
  var LEN = 13600, ST = [2600, 4600, 6600, 8600], SHEETS = 13, PILE_X = 150, PILE_BOTTOM = 900, SHEET_H = 30;
  var STAMP = { reject: "red", approve: "green", dispute: "yellow" };
  var DAYS = (Date.parse(D.asOf) - Date.parse(D.filed)) / 86400000;

  Pitch.scene({
    id: "dominga",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "aprobado", label: "2021: aprobado", atMs: 3700 }, { id: "rechazado", label: "2023 y 2025: rechazado", atMs: 5700 }, { id: "disputa", label: "Hoy: en disputa", atMs: 7700 }],
    transition: { in: "iris-pages" },
    mount: function (root) {
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);

      var years = U.el("div", { class: "dom-years", style: "opacity:0" }, root);
      var yNum = U.el("span", { class: "big blue", text: "0" }, years);
      U.el("span", { class: "dom-years-u", text: " " + C.years_unit_es }, years);
      U.el("div", { class: "note", style: "position:static", text: C.years_es }, years);

      var sheets = U.range(SHEETS).map(function (i) {
        var top = PILE_BOTTOM - (i + 1) * SHEET_H, skew = (U.rand(i + 7) - 0.5) * 18;
        return U.el("div", { class: "dom-sheet", "data-landing": "", style: "left:" + (PILE_X + skew) + "px;top:" + top + "px;opacity:0" }, root);
      });
      U.el("div", { class: "dom-pile-y", text: D.filed.slice(0, 4), style: "left:" + (PILE_X + 400) + "px;top:" + (PILE_BOTTOM - SHEET_H) + "px" }, root);
      U.el("div", { class: "dom-pile-y", text: C.today_es, style: "left:" + (PILE_X + 400) + "px;top:" + (PILE_BOTTOM - SHEETS * SHEET_H) + "px" }, root);

      var doc = U.el("div", { class: "dom-doc", style: "opacity:0" }, root);
      U.el("div", { class: "dom-doc-h", text: C.doc_es }, doc);
      U.range(9).forEach(function (i) { U.el("i", { style: "width:" + (60 + U.rand(i + 30) * 35) + "%" }, doc); });
      var stamps = D.events.filter(function (e) { return STAMP[e.kind]; }).map(function (e, i) {
        var rot = [-8, 6, -5, 7][i % 4];
        var st = U.el("div", { class: "stamp " + STAMP[e.kind], style: "left:" + [50, 190, 40, 170][i % 4] + "px;top:" + (130 + i * 145) + "px;opacity:0", "data-rot": rot }, doc);
        U.el("b", { text: e.text_es }, st);
        U.el("span", { text: e.short_es }, st);
        return st;
      });

      var facts = [["people", "yellow", Pitch.fig("D2").value, C.obs_es], ["services", "green", Pitch.fig("D2").agencies, C.agencies_es]].map(function (f, i) {
        var card = U.el("div", { class: "card dom-fact", style: "top:" + (300 + i * 230) + "px;opacity:0" }, root);
        Pitch.icon(card, f[0], f[1]);
        var n = U.el("div", { class: "big " + f[1], text: "0" }, card);
        U.el("div", { class: "dom-fact-t", text: f[3] }, card);
        return { card: card, n: n, v: f[2] };
      });
      var rato = U.el("div", { class: "dom-rato", text: C.rato_es, style: "opacity:0" }, root);
      U.el("div", { class: "src", style: "left:110px;bottom:28px", text: C.source_es }, root);

      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 500, function (e) { title.style.opacity = e; years.style.opacity = e; });
      tl.at(0, 2300, function (e) {
        var k = SHEETS * e;
        sheets.forEach(function (s, i) { var on = U.clamp(k - i, 0, 1); s.style.opacity = on; s.style.transform = "translateY(" + (1 - on) * -20 + "px)"; });
        yNum.textContent = U.dec((DAYS * e) / 365.25, 1);
      }, { ease: "cubicOut" });
      tl.at(1200, 600, function (e) { doc.style.opacity = e; doc.style.transform = "translateY(" + (1 - e) * 24 + "px)"; }, { ease: "cubicOut" });
      stamps.forEach(function (st, i) {
        tl.at(ST[i], 500, function (e) {
          st.style.opacity = U.clamp(e * 2, 0, 1);
          st.style.transform = "rotate(" + st.getAttribute("data-rot") + "deg) scale(" + U.lerp(1.8, 1, e) + ")";
        }, { ease: "backOut" });
      });
      facts.forEach(function (f, i) {
        tl.at(9600 + i * 700, 600, function (e) { f.card.style.opacity = e; f.card.style.transform = "translateX(" + (1 - e) * 30 + "px)"; }, { ease: "cubicOut" });
        tl.at(9800 + i * 700, 1200, function (e) { f.n.textContent = U.int(f.v * e); }, { ease: "cubicOut" });
      });
      tl.at(11800, 800, function (e) { rato.style.opacity = e; rato.style.transform = "translateY(" + (1 - e) * 16 + "px)"; }, { ease: "cubicOut" });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
