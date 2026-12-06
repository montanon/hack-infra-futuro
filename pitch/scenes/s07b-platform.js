/* Scene: what Territoria's agent does, measured on a real expediente (ST5, AG1-AG5). First a
   race: the SEA took 53 days to its first ICSARA, the agent under a minute. Then three facts from
   the team's evaluation (share of the State's observations anticipated, share of the agent's
   observations that match a real one, cost per review). ST5 is the development case: said on
   the slide. One click per part. */
(function () {
  "use strict";
  var U = Pitch.util;
  var N = Pitch.data.notes.scenes.platform, C = N.copy_es;
  var LEN = 10400, BEATS = [3800, 7800], TX = 700, TW = 1110;

  Pitch.scene({
    id: "platform",
    title: N.title_es,
    slotMs: N.slotMs,
    beats: [{ id: "resultados", label: "Lo que encuentra", atMs: BEATS[0] }, { id: "frase", label: "El titular llega preparado", atMs: BEATS[1] }],
    transition: { in: "fade" },
    mount: function (root) {
      var ag1 = Pitch.fig("AG1"), ag2 = Pitch.fig("AG2"), ag4 = Pitch.fig("AG4"), ag5 = Pitch.fig("AG5");
      var title = U.el("div", { class: "slide-title", html: N.title_es + "<small>" + C.subtitle_es + "</small>" }, root);
      var tag = U.el("span", { class: "tag", text: C.tag_es, style: "right:110px;top:78px;opacity:0" }, root);

      /* The race */
      function lane(top, label, cls) {
        var l = U.el("div", { class: "race-l", text: label, style: "top:" + top + "px;opacity:0" }, root);
        var track = U.el("div", { class: "race-track", style: "left:" + TX + "px;top:" + (top - 6) + "px;width:" + TW + "px;opacity:0" }, root);
        var bar = U.el("i", { class: "race-bar " + cls }, track);
        var val = U.el("b", { class: "race-v " + cls }, track);
        return { l: l, track: track, bar: bar, val: val };
      }
      var sea = lane(240, C.sea_es, "red"), agent = lane(350, C.agent_es, "green");
      var check = Pitch.icon(agent.track, "check", "green race-check");

      /* Three facts */
      var facts = [
        [C.recall_big_es, C.recall_es, C.recall_sub_es.replace("{n}", ag2.value).replace("{m}", ag2.of).replace("{b}", ag2.best), "blue"],
        [C.prec_big_es, C.prec_es, "", "blue"],
        [C.cost_big_es, C.cost_es, "", "green"],
      ].map(function (f, i) {
        var c = U.el("div", { class: "card ag-card", style: "left:" + (110 + i * 580) + "px;opacity:0" }, root);
        U.el("div", { class: "big " + f[3], text: f[0] }, c);
        U.el("div", { class: "ag-t", text: f[1] }, c);
        if (f[2]) U.el("div", { class: "ag-s", text: f[2] }, c);
        return c;
      });
      var line = U.el("div", { class: "ag-line", text: C.line_es || N.notes_es[2], style: "opacity:0" }, root);
      var foot = U.el("div", { class: "note", style: "left:110px;right:110px;bottom:34px;opacity:0", text: C.foot_es.replace("{obs}", ag5.value).replace("{bodies}", ag5.bodies) }, root);

      function show(el, dy) { return function (e) { el.style.opacity = e; el.style.transform = "translateY(" + (1 - e) * (dy || 20) + "px)"; }; }
      var tl = Pitch.timeline({ lengthMs: LEN });
      tl.at(0, 700, function (e) { title.style.opacity = e; tag.style.opacity = e; });
      [sea, agent].forEach(function (r, i) { tl.at(300 + i * 200, 500, function (e) { r.l.style.opacity = e; r.track.style.opacity = e; }); });
      tl.at(900, 2600, function (e) {
        sea.bar.style.width = 100 * e + "%";
        sea.val.textContent = C.sea_val_es.replace("{n}", U.int(ag1.value * e));
      }, { ease: "linear" });
      tl.at(1000, 400, function (e) {
        agent.bar.style.width = 14 * e + "px";
        agent.val.textContent = C.agent_val_es;
        agent.val.style.opacity = e; check.style.opacity = e; check.style.transform = "scale(" + U.lerp(0.4, 1, e) + ")";
      }, { ease: "backOut" });
      facts.forEach(function (f, i) { tl.at(BEATS[0] + 200 + i * 700, 600, show(f), { ease: "cubicOut" }); });
      tl.at(BEATS[0] + 2600, 800, function (e) { foot.style.opacity = e; });
      tl.at(BEATS[1] + 200, 800, show(line), { ease: "cubicOut" });
      return { timeline: tl, destroy: function () {} };
    },
  });
})();
