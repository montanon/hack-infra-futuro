// Runs inside the page (page.evaluate): geometry checks of the visible frame.
// - overflow: a visible text box leaves the 1920x1080 stage, or a .fit element is clipped
// - overlap: two visible DOM text boxes (not parent/child) intersect by more than 6 px in both axes
// - boxes (last frame only): .card/.counter/.page boxes and circle[data-mark] dots must not intersect
// - numbers: numeric tokens visible in the scene root (for evidence/numbers.md)
export function frameChecks(last) {
  const stage = document.getElementById("stage").getBoundingClientRect();
  const k = stage.width / 1920;
  const root = Pitch.current().root;
  const visible = (el) => {
    for (let n = el; n && n !== document.body; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.05) return false;
    }
    return true;
  };
  const leaves = [...root.querySelectorAll("*")].filter((el) => {
    if (el.closest("svg") && el.tagName.toLowerCase() !== "text" && el.tagName.toLowerCase() !== "div") return false;
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    return own && visible(el);
  });
  const name = (el) => `${el.tagName.toLowerCase()}.${(el.getAttribute("class") || "").split(" ")[0]} "${el.textContent.trim().slice(0, 32)}"`;
  const overflow = [], overlap = [];
  const rects = leaves.map((el) => ({ el, r: el.getBoundingClientRect() }));
  rects.forEach(({ el, r }) => {
    const m = 2 * k;
    if (r.left < stage.left - m || r.top < stage.top - m || r.right > stage.right + m || r.bottom > stage.bottom + m) overflow.push(name(el));
  });
  root.querySelectorAll(".card, .ev, .panel, .demo-item").forEach((el) => {
    if (visible(el) && (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2)) overflow.push("recortado " + name(el));
  });
  for (let i = 0; i < rects.length; i++) {
    for (let j = i + 1; j < rects.length; j++) {
      const a = rects[i], b = rects[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      if (a.el.closest("svg") && b.el.closest("svg")) continue;
      const dx = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
      const dy = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      const small = Math.min(a.r.width * a.r.height, b.r.width * b.r.height);
      if (dx > 6 * k && dy > 6 * k && (dx * dy) / small > 0.2) overlap.push(name(a.el) + " × " + name(b.el));
    }
  }
  if (last) { // final frame: boxes (cards, counters, page tiles) and marker dots must not collide
    const hit = (a, b, pad) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > pad && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > pad;
    const label = (el) => `${el.tagName.toLowerCase()}.${(el.getAttribute("class") || "").split(" ").slice(0, 2).join(".")} "${el.textContent.trim().slice(0, 24)}"`;
    const boxes = [...root.querySelectorAll(".card, .counter, .page")].filter(visible).map((el) => ({ el, r: el.getBoundingClientRect() }));
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      if (a.el.matches(".page") && b.el.matches(".page")) continue;
      if (hit(a.r, b.r, 4 * k)) overlap.push("caja " + label(a.el) + " × " + label(b.el));
    }
    const dots = [...root.querySelectorAll("circle[data-mark]")].filter(visible).map((el) => ({ el, r: el.getBoundingClientRect() }));
    dots.forEach((d, i) => {
      const dn = `punto ${d.el.getAttribute("cx")},${d.el.getAttribute("cy")}`;
      boxes.forEach((b) => { if (hit(d.r, b.r, 4 * k)) overlap.push(dn + " × " + label(b.el)); });
      dots.slice(i + 1).forEach((o) => { if (hit(d.r, o.r, 4 * k)) overlap.push(dn + " × punto " + o.el.getAttribute("cx")); });
    });
  }
  const text = leaves.map((el) => el.textContent).join(" | ");
  const numbers = [...new Set(text.match(/\d[\d.,]*/g) || [])];
  return { overflow, overlap, numbers };
}
