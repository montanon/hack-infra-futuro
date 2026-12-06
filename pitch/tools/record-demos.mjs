// Records the demo clips of scene 7 from the running platform (nothing is mocked): five short
// videos of the real web app against a demo database, converted to webm and mp4, and the manifest
// the scene reads (demos/manifest.js).
//
// Needs, already running: the platform API (dev auth mode) on a demo database, a fresh Kimal
// simulation (`make demo-reset CASE=kimal` prints its case id) and the web dev server.
// Usage:
//   node record-demos.mjs --case <N> [--web http://localhost:5173] [--only mapa,titular,...]
// The clips take the case forward (ICSARA, one answer, the Adenda, PAC closed, ICE issued), so
// run it on a fresh simulation each time. ffmpeg must be on the PATH. With --only, the manifest keeps
// the clips not recorded this time. For the ICSARA text, the simulation needs the private submodule
// (or the export of scripts.seia_replay.observation_text, named by HIF_ICSARA_TEXT).
//
// Two recording aids, neither a feature of the app: a drawn cursor (headless video shows none) and
// the map camera driven through maplibre's own flyTo (a person would drag and zoom instead).
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const here = dirname(fileURLToPath(import.meta.url));
const demos = join(here, "..", "demos");
const clipsDir = join(demos, "clips");
const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const caseId = Number(opt("--case"));
const web = opt("--web", "http://localhost:5173").replace(/\/$/, "");
const only = (opt("--only", "") || "").split(",").filter(Boolean);
if (!Number.isInteger(caseId) || caseId <= 0) {
  console.error("Falta --case <N> (el caso que imprime `make demo-reset CASE=kimal`)");
  process.exit(2);
}
const SIZE = { width: 1280, height: 720 };
const KIMAL = { name: "Línea de Transmisión Eléctrica HVDC Kimal - Lo Aguirre", lnglat: [-69.46539, -22.3061] };

// The clips, in recording order (each one leaves the case where the next one starts).
const CLIPS = [
  {
    id: "mapa", title_es: "Mapa de proyectos",
    caption_es: "Filtras, vuelas a Kimal y abres su ficha.",
    run: recordMapa,
  },
  {
    id: "titular", title_es: "Vista del titular",
    caption_es: "Su etapa y qué le toca, con la ley.",
    run: recordTitular,
  },
  {
    id: "observaciones", title_es: "Observaciones del ICSARA",
    caption_es: "Responde el ICSARA real, por capítulo.",
    prep: emitIcsara,
    run: recordObservaciones,
  },
  {
    id: "evaluador", title_es: "Vista del evaluador",
    caption_es: "El ICE espera el cierre de la participación.",
    prep: fileAdenda,
    run: recordEvaluador,
  },
  {
    // HIF-246: the agent's pre-filing review replays one recorded model run (its screen says so);
    // nothing here calls a model.
    id: "revision", title_es: "Revisión con el agente",
    caption_es: "Revisa tu DIA con precedentes del SEA.",
    viewport: { width: 1024, height: 576 },
    run: recordRevision,
  },
];

// ---- recording aids ------------------------------------------------------------------------

// A visible cursor and click ring, drawn over the page (headless video has no cursor).
const CURSOR = `(() => {
  const add = () => {
    if (document.getElementById("__rec_cursor")) return;
    const c = document.createElement("div");
    c.id = "__rec_cursor";
    c.style.cssText = "position:fixed;z-index:2147483647;pointer-events:none;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;background:rgba(229,57,53,.55);border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.35);left:-50px;top:-50px;transition:transform .12s";
    document.documentElement.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.left = e.clientX + "px"; c.style.top = e.clientY + "px"; }, true);
    addEventListener("mousedown", () => { c.style.transform = "scale(1.8)"; }, true);
    addEventListener("mouseup", () => { c.style.transform = "scale(1)"; }, true);
  };
  if (document.documentElement) add(); else addEventListener("DOMContentLoaded", add);
})();`;

async function glide(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error("sin caja para " + locator);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 18 });
  await page.waitForTimeout(250);
  return box;
}
async function click(page, locator) {
  const box = await glide(page, locator);
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
}
async function scrollTo(page, locator, block = "center") {
  await locator.evaluate((el, b) => el.scrollIntoView({ behavior: "smooth", block: b }), block);
  await page.waitForTimeout(900);
}
// A move's button, then the confirm dialog's confirming button (the one that is not "Cancelar").
async function move(page, label) {
  await click(page, page.getByRole("button", { name: label, exact: true }).first());
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  await page.waitForTimeout(900);
  await click(page, dialog.getByRole("button").filter({ hasNotText: "Cancelar" }).last());
  await dialog.waitFor({ state: "detached" });
}

// One clip: a fresh context recording video; `run` returns when the clip's last frame is on
// screen. The lead-in (page load) is cut off by ffmpeg.
async function record(browser, clip, tmp) {
  // A clip with `viewport` smaller than SIZE is scaled up to the video: its text reads larger.
  const context = await browser.newContext({ viewport: clip.viewport || SIZE, deviceScaleFactor: 1, recordVideo: { dir: tmp, size: SIZE } });
  await context.addInitScript(CURSOR);
  context.setDefaultTimeout(25000);
  const page = await context.newPage();
  const t0 = Date.now();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  let start = 0;
  await clip.run(page, () => { start = Date.now(); });
  const seconds = (Date.now() - start) / 1000;
  const video = page.video();
  await context.close();
  const raw = await video.path();
  return { raw, from: (start - t0) / 1000, seconds, errors };
}

function encode(raw, from, seconds, name) {
  const base = join(clipsDir, name);
  const common = ["-y", "-loglevel", "error", "-ss", from.toFixed(2), "-i", raw, "-t", seconds.toFixed(2), "-an", "-r", "25"];
  execFileSync("ffmpeg", [...common, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "40", "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", base + ".webm"]);
  execFileSync("ffmpeg", [...common, "-c:v", "libx264", "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p", "-movflags", "+faststart", base + ".mp4"]);
  const mb = (f) => (statSync(f).size / 1e6).toFixed(2);
  return `${name}: ${seconds.toFixed(1)} s, webm ${mb(base + ".webm")} MB, mp4 ${mb(base + ".mp4")} MB`;
}

// ---- the clips ---------------------------------------------------------------------------

async function recordMapa(page, start) {
  await page.goto(`${web}/?screen=mapa`);
  await page.getByText(/\d+ proyectos/).first().waitFor({ timeout: 30000 });
  // Expose the map once it renders a frame (the camera is the recorder's hand on the map).
  const url = await page.evaluate(() => performance.getEntriesByType("resource").map((e) => e.name).find((n) => /deps\/maplibre-gl\.js/.test(n)));
  if (!url) throw new Error("no encontré maplibre-gl entre los recursos (¿servidor de desarrollo de Vite?)");
  await page.evaluate(async (u) => {
    const m = await import(u);
    const M = (m.default || m).Map;
    for (const k of ["_render", "triggerRepaint", "fire"]) {
      const o = M.prototype[k];
      M.prototype[k] = function (...a) { window.__recMap = this; return o.apply(this, a); };
    }
  }, url);
  await page.mouse.move(900, 400, { steps: 4 });
  await page.waitForFunction(() => window.__recMap && window.__recMap.loaded());
  await page.waitForTimeout(3500); // tiles and points settle before the clip starts
  start();
  await page.waitForTimeout(1200);
  const select = page.locator("select").first();
  await glide(page, select);
  const value = await select.evaluate((s) => [...s.options].find((o) => o.text.startsWith("b.1) Líneas de transmisión")).value);
  await select.selectOption(value);
  await page.waitForTimeout(1500);
  await page.mouse.move(760, 380, { steps: 15 });
  await page.evaluate((c) => { window.__recMap.flyTo({ center: c, zoom: 13.5, pitch: 0, bearing: 0, speed: 0.9, curve: 1.5, essential: true }); }, KIMAL.lnglat);
  await page.waitForFunction(() => !window.__recMap.isMoving(), null, { timeout: 20000 });
  await page.waitForTimeout(700);
  const pt = await page.evaluate((c) => window.__recMap.project(c), KIMAL.lnglat);
  const canvas = await page.getByTestId("chile-map-canvas").boundingBox();
  await page.mouse.move(canvas.x + pt.x, canvas.y + pt.y, { steps: 18 });
  await page.waitForTimeout(400);
  await page.mouse.click(canvas.x + pt.x, canvas.y + pt.y);
  await page.getByText("Ficha del proyecto", { exact: false }).first().waitFor();
  await page.getByText(KIMAL.name).first().waitFor();
  await page.waitForTimeout(1200);
  // Pull back with the card open, to a regional view (Calama, Tocopilla, Antofagasta), not bare desert;
  // the centre sits south of Kimal so its point stays above the card.
  await page.evaluate((c) => { window.__recMap.easeTo({ center: [c[0] - 0.3, c[1] - 1.4], zoom: 7.3, pitch: 25, duration: 2400, essential: true }); }, KIMAL.lnglat);
  await page.waitForFunction(() => !window.__recMap.isMoving(), null, { timeout: 20000 });
  await page.waitForTimeout(2200);
}

async function openKimal(page) {
  await page.goto(`${web}/?screen=titular&rol=titular`);
  // Old simulations of Kimal stay listed: open the one being recorded.
  const row = page.locator("tr, li, [role=row]", { hasText: `#${caseId}` }).getByText(KIMAL.name, { exact: true }).first();
  await row.waitFor();
  return row;
}

async function recordTitular(page, start) {
  const row = await openKimal(page);
  await page.waitForTimeout(1000);
  start();
  await page.waitForTimeout(1500);
  await click(page, row);
  await page.getByText("¿En qué va?").waitFor();
  await page.waitForTimeout(2500);
  const now = page.getByRole("tabpanel").first();
  await scrollTo(page, now, "start");
  await page.waitForTimeout(2500);
  // The recommended step for this stage, taken: it is recorded and the stage stays.
  await move(page, "Publicar extracto");
  await page.waitForTimeout(2800);
}

async function recordObservaciones(page, start) {
  const row = await openKimal(page);
  await click(page, row);
  await page.getByText("¿En qué va?").waitFor();
  await page.waitForTimeout(800);
  start();
  await page.waitForTimeout(800);
  const tab = page.getByRole("tab", { name: "Preguntas del SEA (ICSARA)" });
  await click(page, tab);
  await page.getByText(/Respondiste 0 de \d+/).waitFor();
  await page.waitForTimeout(800);
  await scrollTo(page, page.getByText(/^ICSARA N° 1/).first(), "start");
  await page.waitForTimeout(1500);
  // The first observation: the SEA's own text, then the titular's answer under it.
  const heading = page.getByText(/^Observación \d+$/).first();
  await scrollTo(page, heading, "start");
  await page.evaluate(() => window.scrollBy({ top: -70, behavior: "smooth" }));
  await page.waitForTimeout(2200);
  const box = page.getByRole("textbox", { name: /Tu respuesta a la observación/ }).first();
  await click(page, box);
  await box.pressSequentially("En la Adenda, Anexo 1-10, incorporamos el umbral de escorrentía de la estructura 50.", { delay: 26 });
  await page.getByText("Guardado").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(2200);
}

async function recordRevision(page, start) {
  await page.goto(`${web}/?screen=nuevo-ingreso&rol=titular`);
  const review = page.getByRole("button", { name: "Revisar con el agente" });
  await review.waitFor();
  await page.waitForTimeout(1000);
  start();
  await page.waitForTimeout(800);
  await click(page, review);
  // The agent works down the chapters (the screen scrolls itself); let it reach the first findings.
  await page.getByText(/^Observación del agente/i).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(3800);
  // The result: the blind test against ST5's real ICSARA.
  await click(page, page.getByRole("link", { name: "Prueba ciega" }).or(page.getByRole("button", { name: "Prueba ciega" })).first());
  const skip = page.getByRole("button", { name: "Saltar al resultado" });
  await skip.waitFor();
  await page.waitForTimeout(900);
  await click(page, skip);
  const result = page.getByText(/\d+ de 125/).first();
  await result.waitFor();
  await page.waitForTimeout(1200);
  await scrollTo(page, result, "center");
  await page.waitForTimeout(2500);
}

async function recordEvaluador(page, start) {
  await page.goto(`${web}/?screen=evaluador&rol=evaluador&caso=${caseId}`);
  await page.getByText("Qué puedes hacer ahora").waitFor();
  await page.waitForTimeout(1000);
  start();
  await page.waitForTimeout(700);
  // The moves, each with its "Fundamento"; the ICE is refused until the PAC is closed.
  const refused = page.getByText(/Falta acreditar: que se cierre la participación ciudadana/).first();
  await scrollTo(page, refused, "center");
  await glide(page, refused);
  await page.waitForTimeout(1600);
  await move(page, "Cerrar participación ciudadana");
  await page.waitForTimeout(800);
  const ice = page.getByRole("button", { name: "Emitir ICE", exact: true }).first();
  await scrollTo(page, ice, "center");
  await move(page, "Emitir ICE");
  await page.waitForTimeout(900);
  await scrollTo(page, page.getByText("¿En qué va?"), "start");
  await page.waitForTimeout(2000);
}

// ---- steps between clips (not recorded; the same buttons a person would press) -----------

async function emitIcsara(browser) {
  const page = await browser.newPage({ viewport: SIZE });
  page.setDefaultTimeout(25000);
  await page.goto(`${web}/?screen=evaluador&rol=evaluador&caso=${caseId}`);
  await page.getByText("Qué puedes hacer ahora").waitFor();
  await move(page, "Emitir ICSARA");
  await page.waitForTimeout(1000);
  await page.close();
}

function tinyPdf() {
  const text = "Adenda de la simulacion Kimal - Lo Aguirre (demo)";
  const objs = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    null,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  const stream = `BT /F1 14 Tf 60 780 Td (${text}) Tj ET`;
  objs[3] = `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`;
  let out = "%PDF-1.4\n";
  const offsets = objs.map((o, i) => { const at = out.length; out += `${i + 1} 0 obj\n${o}\nendobj\n`; return at; });
  const xref = out.length;
  out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map((o) => String(o).padStart(10, "0") + " 00000 n \n").join("");
  out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, "latin1");
}

async function fileAdenda(browser) {
  const page = await browser.newPage({ viewport: SIZE });
  page.setDefaultTimeout(25000);
  await click(page, await openKimal(page));
  await page.getByRole("tab", { name: "Preguntas del SEA (ICSARA)" }).click();
  const bar = page.getByRole("region", { name: "Presentar la Adenda" });
  await bar.waitFor();
  await bar.locator("input[type=file]").setInputFiles({ name: "adenda-simulacion.pdf", mimeType: "application/pdf", buffer: tinyPdf() });
  await bar.getByRole("button", { name: "Presentar la Adenda" }).click();
  await page.getByText(/Ya presentaste la Adenda|Adenda presentada/).first().waitFor({ timeout: 20000 });
  await page.close();
}

// ---- main --------------------------------------------------------------------------------

mkdirSync(clipsDir, { recursive: true });
const tmp = mkdtempSync(join(tmpdir(), "pitch-rec-"));
const browser = await chromium.launch({ channel: "chrome", headless: true });
const done = [];
try {
  for (const clip of CLIPS) {
    if (only.length && !only.includes(clip.id)) continue;
    if (clip.prep) await clip.prep(browser);
    const r = await record(browser, clip, tmp);
    if (r.errors.length) console.warn(`${clip.id}: errores en la página:\n  ` + r.errors.join("\n  "));
    console.log(encode(r.raw, r.from, r.seconds, clip.id));
    done.push({ id: clip.id, clip: "clips/" + clip.id, title_es: clip.title_es, caption_es: clip.caption_es, seconds: Math.round(r.seconds * 10) / 10 });
  }
} finally {
  await browser.close();
  rmSync(tmp, { recursive: true, force: true });
}
// The manifest keeps the clips not recorded this time (--only), in CLIPS order.
const file = join(demos, "manifest.js");
const old = existsSync(file) ? readFileSync(file, "utf8") : "";
const kept = old.includes("Pitch.demos = ") ? JSON.parse(old.slice(old.indexOf("Pitch.demos = ") + 14).replace(/;\s*$/, "")).scenes : [];
const byId = Object.fromEntries([...kept, ...done].map((c) => [c.id, c]));
const scenes = CLIPS.map((c) => byId[c.id]).filter(Boolean);
writeFileSync(file,
  "/* Generated by tools/record-demos.mjs from the running platform (no mock). Re-record:\n" +
  "   see pitch/README.md. Each clip: demos/<clip>.webm and .mp4. */\n" +
  "Pitch.demos = " + JSON.stringify({ version: 1, scenes }, null, 2) + ";\n");
console.log("manifest.js: " + scenes.map((c) => c.id).join(", "));
