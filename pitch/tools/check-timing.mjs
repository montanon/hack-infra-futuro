// Narration timing: slots add up to 2:00-3:00; each scene's words fit its slot at 150 wpm; the whole
// script fits 3:00 at 130 wpm. Usage: node check-timing.mjs
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const file = join(dirname(fileURLToPath(import.meta.url)), "..", "content", "notes.js");
const text = readFileSync(file, "utf8");
const notes = JSON.parse(text.slice(text.search(/^Pitch\.[\w.]+ = /m) + text.match(/^Pitch\.[\w.]+ = /m)[0].length, text.lastIndexOf("}") + 1));
let slots = 0, words = 0, bad = 0;
for (const [id, s] of Object.entries(notes.scenes)) {
  if (s.budget === false) continue;   // the sources slide is not narrated and not part of the 2:00-3:00
  const w = s.notes_es.join(" ").trim().split(/\s+/).length;
  const fits = (w / 150) * 60000 <= s.slotMs;
  slots += s.slotMs; words += w; if (!fits) bad++;
  console.log(`${fits ? "ok " : "LARGO"} ${id.padEnd(11)} ${String(w).padStart(3)} palabras  ${(w / 150 * 60).toFixed(1)} s a 150 ppm  /  ${s.slotMs / 1000} s`);
}
const total130 = (words / 130) * 60;
console.log(`total: ${words} palabras, plazas ${slots / 1000} s, ${total130.toFixed(0)} s a 130 ppm`);
const ok = !bad && slots >= 120000 && slots <= 180000 && total130 <= 180;
console.log(ok ? "OK" : "FUERA DE RANGO");
process.exit(ok ? 0 : 1);
