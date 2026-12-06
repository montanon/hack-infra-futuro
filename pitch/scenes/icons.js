/* Small line-art icons shared by the explanatory scenes (actors of the SEIA, documents, stamps).
   Each returns an SVG string drawn in a 64x64 box with currentColor, so CSS sets the colour. */
(function () {
  "use strict";
  var S = function (body) { return '<svg viewBox="0 0 64 64" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">' + body + "</svg>"; };
  Pitch.icons = {
    company: S('<path d="M8 56V30l14 8V30l14 8V16h10v40z"/><path d="M8 56h48"/><path d="M40 10h4v6"/>'),
    sea: S('<path d="M8 24L32 10l24 14z"/><path d="M14 28v20M26 28v20M38 28v20M50 28v20"/><path d="M8 54h48"/>'),
    services: S('<rect x="6" y="26" width="16" height="28" rx="2"/><rect x="24" y="14" width="16" height="40" rx="2"/><rect x="42" y="30" width="16" height="24" rx="2"/><path d="M11 34h6M11 42h6M29 22h6M29 30h6M29 38h6M47 38h6M47 46h6"/>'),
    people: S('<circle cx="22" cy="20" r="7"/><path d="M8 52v-6a14 14 0 0 1 28 0v6"/><circle cx="44" cy="24" r="6"/><path d="M38 52v-4a12 12 0 0 1 20-8"/>'),
    ministers: S('<circle cx="16" cy="22" r="6"/><circle cx="32" cy="18" r="6"/><circle cx="48" cy="22" r="6"/><path d="M6 54h52M10 54V40h44v14"/>'),
    court: S('<path d="M32 10v44M18 54h28"/><path d="M12 20h40"/><path d="M12 20l-7 16h14zM52 20l-7 16h14z"/>'),
    doc: S('<path d="M16 6h22l12 12v40H16z"/><path d="M38 6v12h12"/><path d="M23 30h18M23 38h18M23 46h12"/>'),
    screen: S('<rect x="6" y="10" width="52" height="34" rx="3"/><path d="M22 54h20M32 44v10"/>'),
    agent: S('<rect x="14" y="20" width="36" height="28" rx="8"/><circle cx="26" cy="34" r="3"/><circle cx="38" cy="34" r="3"/><path d="M32 20v-8M28 12h8"/><path d="M8 32v6M56 32v6"/>'),
    check: S('<path d="M12 34l12 12 28-28"/>'),
    territoria: '<svg viewBox="0 0 84 72" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="5"><circle cx="12" cy="12" r="8"/><circle cx="42" cy="12" r="8"/><circle cx="72" cy="12" r="8"/><path d="M20 12h14M50 12h14M42 20v28"/></g><circle cx="42" cy="58" r="9" fill="var(--c-red)"/></svg>',
    mine: S('<path d="M6 54l16-26 10 12 8-10 18 24z"/><path d="M40 14l12 12M46 8l-8 22"/>'),
    ship: S('<path d="M8 40h48l-6 12H14z"/><path d="M16 40V28h22v12M24 28V18h8v10"/><path d="M42 40V32h8"/>'),
    house: S('<path d="M10 30L32 12l22 18"/><path d="M16 26v28h32V26"/><path d="M27 54V40h10v14"/>'),
    bolt: S('<path d="M36 6L14 36h16l-4 22 24-32H34z"/>'),
    drop: S('<path d="M32 8C24 22 14 32 14 42a18 18 0 0 0 36 0C50 32 40 22 32 8z"/><path d="M24 44a8 8 0 0 0 8 8"/>'),
    clock: S('<circle cx="32" cy="34" r="22"/><path d="M32 20v14l10 6"/><path d="M26 6h12"/>'),
  };
  /* The Territoria brand: mark + name. */
  Pitch.brand = function (parent, cls, style) {
    var b = Pitch.util.el("div", { class: "brand " + (cls || ""), style: style || "" }, parent);
    Pitch.util.el("span", { class: "brand-mark", html: Pitch.icons.territoria }, b);
    Pitch.util.el("b", { text: "Territoria" }, b);
    return b;
  };
  /* An icon inside a positioned element: Pitch.icon(parent, "sea", "cls", "left:..;top:..") */
  Pitch.icon = function (parent, name, cls, style) {
    return Pitch.util.el("div", { class: "ico " + (cls || ""), style: style || "", html: Pitch.icons[name] }, parent);
  };
})();
