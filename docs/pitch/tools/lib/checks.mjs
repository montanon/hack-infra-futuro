// Runs inside the page (page.evaluate): geometry checks of the visible frame.
// - overflow: a visible text box leaves the 1920x1080 stage, or a .fit element is clipped
// - overlap: two visible DOM text boxes (not parent/child) intersect by more than 6 px in both axes
// - numbers: numeric tokens visible in the scene root (for evidence/numbers.md)
export function frameChecks() {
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
  const text = leaves.map((el) => el.textContent).join(" | ");
  const numbers = [...new Set(text.match(/\d[\d.,]*/g) || [])];
  return { overflow, overlap, numbers };
}
