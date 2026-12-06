// Records the demo clips of scene 7 from the running platform (nothing is mocked): five short
// videos of the real web app against a demo database, converted to webm and mp4, and the manifest
// the scene reads (demos/manifest.js).
//
// Needs, already running: the platform API (dev auth mode) on a demo database seeded with the
// private submodule, a fresh Kimal simulation (`make demo-reset CASE=kimal` prints its case id),
// Kimal's replay case (the real expediente, `--replay <N>`) and the web dev server.
// Usage:
//   node record-demos.mjs --case <N> --replay <M> [--web http://localhost:5173] [--only mapa,...]
// "recorrido" takes the simulation forward (observation, ICSARA, Adenda, PAC closed, ICE), so run it
// on a fresh simulation each time. "guia" reads the filing "ingreso" leaves in the browser, so
// record them in order (one browser profile is kept across clips). ffmpeg must be on the PATH.
//
// Recording aids, none a feature of the app: a drawn cursor (headless video shows none), the map
// camera driven through maplibre's own flyTo, and fast-forward: stretches where the screen only
// waits (the agent's paced review, typing, routine clicks) are sped up in the encode, marked by a
// "⏩" badge drawn over the page while they play.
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
const replayId = Number(opt("--replay"));
const web = opt("--web", "http://localhost:5173").replace(/\/$/, "");
const only = (opt("--only", "") || "").split(",").filter(Boolean);
if (!Number.isInteger(caseId) || caseId <= 0 || !Number.isInteger(replayId) || replayId <= 0) {
  console.error("Faltan --case <N> (la simulación de `make demo-reset CASE=kimal`) y --replay <M> (el expediente real)");
  process.exit(2);
}
const SIZE = { width: 1280, height: 720 };
// Captions and scene cards over the page (off: the deck narrates; the spotlights stay).
const CAPTIONS = args.includes("--captions");
const KIMAL = { name: "Línea de Transmisión Eléctrica HVDC Kimal - Lo Aguirre", lnglat: [-69.46539, -22.32012] };

// The clips, in recording order.
const CLIPS = [
  { id: "mapa", title_es: "Mapa de proyectos", caption_es: "Filtras, vuelas a Kimal y abres su ficha.", viewport: { width: 1152, height: 648 }, run: recordMapa },
  {
    id: "real", title_es: "El expediente real",
    caption_es: "Kimal: 744 días, reconstruido paso a paso.",
    viewport: { width: 1024, height: 576 }, run: recordReal,
  },
  {
    // HIF-246: the agent's pre-filing review replays one recorded model run (its screen says so).
    id: "ingreso", title_es: "El agente revisa antes de presentar",
    caption_es: "La empresa corrige su DIA antes del SEA.",
    viewport: { width: 1024, height: 576 }, run: recordIngreso,
  },
  {
    // HIF-257: the evaluador's agent proposes ICSARA observations from the same recorded run.
    id: "guia", title_es: "El agente prepara el ICSARA",
    caption_es: "El evaluador incluye, edita y copia.",
    viewport: { width: 1024, height: 576 }, run: recordGuia,
  },
  {
    id: "intro", title_es: "Mapa", caption_es: "Todos los proyectos del SEIA; vuelas a Kimal.",
    viewport: { width: 1024, height: 576 }, run: recordIntro,
  },
  {
    id: "journey", title_es: "Titular, evaluador y vecino",
    caption_es: "Una toma: la empresa presenta con el agente, el SEA revisa con el agente, el vecino observa.",
    viewport: { width: 1024, height: 576 }, run: recordJourney,
  },
  {
    id: "recorrido", title_es: "Un expediente, tres actores",
    caption_es: "Vecino, SEA y titular avanzan el mismo caso.",
    viewport: { width: 1024, height: 576 }, run: recordRecorrido,
  },
];

// ---- recording aids ------------------------------------------------------------------------

// A visible cursor and click ring, drawn over the page (headless video has no cursor).
const CURSOR = `(() => {
  const add = () => {
    if (document.getElementById("__rec_cursor")) return;
    const c = document.createElement("div");
    c.id = "__rec_cursor";
    c.style.cssText = "position:fixed;z-index:2147483647;pointer-events:none;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:rgba(99,102,241,.85);border:3px solid #fff;box-shadow:0 2px 10px rgba(30,27,75,.45);left:-60px;top:-60px;transition:transform .16s cubic-bezier(.2,.8,.2,1)";
    document.documentElement.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.left = e.clientX + "px"; c.style.top = e.clientY + "px"; }, true);
    addEventListener("mousedown", (e) => {
      c.style.transform = "scale(.78)";
      const r = document.createElement("div");
      r.style.cssText = "position:fixed;z-index:2147483646;pointer-events:none;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;border:3px solid rgba(99,102,241,.7);left:" + e.clientX + "px;top:" + e.clientY + "px;transform:scale(1);opacity:.6;transition:transform .45s cubic-bezier(.2,.8,.2,1),opacity .45s cubic-bezier(.2,.8,.2,1)";
      document.documentElement.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = "scale(2.6)"; r.style.opacity = "0"; });
      setTimeout(() => r.remove(), 500);
    }, true);
    addEventListener("mouseup", () => { c.style.transform = "scale(1)"; }, true);
  };
  if (document.documentElement) add(); else addEventListener("DOMContentLoaded", add);
})();`;

async function glide(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  // Let a smooth scroll settle before measuring where to point.
  let box = await locator.boundingBox();
  for (let i = 0; i < 12; i++) {
    await page.waitForTimeout(80);
    const b = await locator.boundingBox();
    if (b && box && Math.abs(b.y - box.y) < 0.5 && Math.abs(b.x - box.x) < 0.5) break;
    box = b;
  }
  if (!box) throw new Error("sin caja para " + locator);
  await humanMove(page, box.x + box.width / 2, box.y + box.height / 2);
  await page.waitForTimeout(160 + Math.random() * 120);
  return box;
}

// A person's hand: a curved path (quadratic Bézier with a sideways bow), eased in and out,
// a small overshoot and settle; its duration grows with the distance.
let hand = { x: 640, y: 360 };
const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
async function humanMove(page, x, y) {
  const dx = x - hand.x, dy = y - hand.y, dist = Math.hypot(dx, dy);
  if (dist < 2) return;
  const bow = Math.min(120, dist * 0.22) * (Math.random() < 0.5 ? -1 : 1);
  const cx = hand.x + dx / 2 - (dy / dist) * bow, cy = hand.y + dy / 2 + (dx / dist) * bow;
  const ox = x + (dx / dist) * Math.min(10, dist * 0.04), oy = y + (dy / dist) * Math.min(10, dist * 0.04);
  const steps = Math.round(Math.min(46, 16 + dist / 18));
  const ms = Math.min(900, 260 + dist * 0.7);
  for (let i = 1; i <= steps; i++) {
    const t = easeInOut(i / steps), u = 1 - t;
    const px = u * u * hand.x + 2 * u * t * cx + t * t * ox, py = u * u * hand.y + 2 * u * t * cy + t * t * oy;
    await page.mouse.move(px, py);
    await page.waitForTimeout(ms / steps);
  }
  for (let i = 1; i <= 5; i++) { await page.mouse.move(ox + ((x - ox) * i) / 5, oy + ((y - oy) * i) / 5); await page.waitForTimeout(16); }
  hand = { x, y };
}
async function click(page, locator) {
  const box = await glide(page, locator);
  await page.mouse.down();
  await page.waitForTimeout(90);
  await page.mouse.up();
  await page.waitForTimeout(220);
}
// An eased scroll (cubic in-out, its length grows with the distance), like a trackpad flick.
async function scrollTo(page, locator, block = "center") {
  const ms = await locator.evaluate((el, b) => {
    const r = el.getBoundingClientRect();
    const target = window.scrollY + r.top - (b === "start" ? 70 : (window.innerHeight - r.height) / 2);
    const from = window.scrollY, to = Math.max(0, Math.min(target, document.documentElement.scrollHeight - window.innerHeight));
    const d = Math.abs(to - from); if (d < 2) return 0;
    const dur = Math.min(1100, 380 + d * 0.45);
    const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    const t0 = performance.now();
    const step = (now) => { const t = Math.min(1, (now - t0) / dur); window.scrollTo(0, from + (to - from) * ease(t)); if (t < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
    return dur;
  }, block);
  await page.waitForTimeout(ms + 120);
}
// A move's button, then the confirm dialog's confirming button (the one that is not "Cancelar").
async function move(page, label) {
  await click(page, page.getByRole("button", { name: label, exact: true }).first());
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  await page.waitForTimeout(1400);
  await click(page, dialog.getByRole("button").filter({ hasNotText: "Cancelar" }).last());
  await dialog.waitFor({ state: "detached" });
}

// A fast-forward badge, shown while the encode speeds the stretch up.
const FF = `(() => {
  window.__recFF = (on, label) => {
    let b = document.getElementById("__rec_ff");
    if (!b) {
      b = document.createElement("div");
      b.id = "__rec_ff";
      b.style.cssText = "position:fixed;z-index:2147483646;right:14px;top:58px;padding:4px 10px;border-radius:999px;font:700 13px/1.2 system-ui,sans-serif;color:#fff;background:rgba(20,20,40,.72);backdrop-filter:blur(4px);pointer-events:none;opacity:0;transition:opacity .2s";
      document.documentElement.appendChild(b);
    }
    if (on) b.textContent = label || "⏩";
    b.style.opacity = on ? "1" : "0";
  };
})();`;


// A lower-third caption (one per beat) and a spotlight ring: recording aids, not app features.
const OVERLAY = `(() => {
  window.__recCap = (text, kicker) => {
    let c = document.getElementById("__rec_cap");
    if (!c) {
      c = document.createElement("div");
      c.id = "__rec_cap";
      c.style.cssText = "position:fixed;z-index:2147483645;left:50%;top:64px;transform:translate(-50%,-8px);max-width:86vw;padding:10px 20px 11px;border-radius:14px;background:rgba(30,27,75,.94);color:#fff;font:600 21px/1.25 system-ui,-apple-system,sans-serif;text-align:center;box-shadow:0 8px 28px rgba(15,12,50,.35);pointer-events:none;opacity:0;transition:opacity .28s,transform .28s";
      document.documentElement.appendChild(c);
    }
    if (!text) { c.style.opacity = "0"; c.style.transform = "translate(-50%,-8px)"; return; }
    c.innerHTML = (kicker ? '<div style="font:700 12px/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#c7d2fe;margin-bottom:5px">' + kicker + '</div>' : '') + text;
    c.style.opacity = "1"; c.style.transform = "translate(-50%,0)";
  };
  window.__recCard = (title, sub) => {
    let c = document.getElementById("__rec_card");
    if (!c) {
      c = document.createElement("div");
      c.id = "__rec_card";
      c.style.cssText = "position:fixed;inset:0;z-index:2147483646;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 60%,#4338ca 100%);color:#fff;font-family:system-ui,-apple-system,sans-serif;text-align:center;opacity:0;transition:opacity .35s;pointer-events:none";
      document.documentElement.appendChild(c);
    }
    if (!title) { c.style.opacity = "0"; return; }
    c.innerHTML = '<div style="font:700 13px/1 system-ui,sans-serif;letter-spacing:.2em;text-transform:uppercase;color:#a5b4fc">' + (sub || "") + '</div><div style="font:700 40px/1.2 system-ui,sans-serif;max-width:80vw">' + title + '</div>';
    c.style.opacity = "1";
  };
  window.__recSpot = (el) => {
    if (!el) return;
    const r = el.getBoundingClientRect();
    const s = document.createElement("div");
    s.style.cssText = "position:fixed;z-index:2147483644;pointer-events:none;border-radius:12px;border:3px solid #6366f1;box-shadow:0 0 0 9999px rgba(20,16,60,.28),0 0 26px rgba(99,102,241,.55);left:" + (r.left - 8) + "px;top:" + (r.top - 8) + "px;width:" + (r.width + 16) + "px;height:" + (r.height + 16) + "px;opacity:0;transform:scale(1);transition:opacity .25s ease-out,transform .45s cubic-bezier(.4,0,.2,1)";
    document.documentElement.appendChild(s);
    requestAnimationFrame(() => { s.style.opacity = "1"; });
    setTimeout(() => { s.style.transform = "scale(1.03)"; }, 250);
    setTimeout(() => { s.style.transform = "scale(1)"; }, 700);
    setTimeout(() => { s.style.transform = "scale(1.03)"; }, 1150);
    setTimeout(() => { s.style.transform = "scale(1)"; }, 1600);
    setTimeout(() => { s.style.opacity = "0"; setTimeout(() => s.remove(), 300); }, 1900);
  };
})();`;
async function cap(page, text, kicker) {
  if (!CAPTIONS) return;
  await page.evaluate(([t, k]) => window.__recCap && window.__recCap(t, k), [text || "", kicker || ""]).catch(() => {});
}
async function card(page, title, sub) {
  if (!CAPTIONS) return;
  await page.evaluate(([t, k]) => window.__recCard && window.__recCard(t, k), [title || "", sub || ""]).catch(() => {});
}
// A scene change: a title card over the old screen, a cut while the next one loads, the card
// again over the new screen, then it fades.
async function scene(page, mark, title, sub, go) {
  await cap(page, "");
  await card(page, title, sub);
  await page.waitForTimeout(1500);
  mark.cut();
  await go();
  await card(page, title, sub);
  await page.waitForTimeout(300);
  mark.speed(1);
  await page.waitForTimeout(500);
  await card(page, "");
  await page.waitForTimeout(450);
}
async function spot(page, locator) {
  await locator.evaluate((el) => window.__recSpot && window.__recSpot(el)).catch(() => {});
}

// One clip: a context recording video, with the profile (localStorage) carried from the clip
// before; `run(page, mark)` calls mark.start() when the clip begins and mark.speed(f, label) to
// change the playback speed from that moment (1 = real time).
let profile; // storageState carried across clips
async function record(browser, clip, tmp) {
  const context = await browser.newContext({
    viewport: clip.viewport || SIZE, deviceScaleFactor: 1, colorScheme: "light",
    recordVideo: { dir: tmp, size: clip.viewport || SIZE }, storageState: profile,
    permissions: ["clipboard-read", "clipboard-write"],
  });
  await context.addInitScript(CURSOR);
  await context.addInitScript(FF);
  await context.addInitScript(OVERLAY);
  context.setDefaultTimeout(30000);
  const page = await context.newPage();
  await page.mouse.move(640, 360);
  hand = { x: 640, y: 360 };
  // Sync flashes: a black frame at the start and at the end, found in the raw video afterwards.
  const flash = async () => {
    await page.evaluate(() => { const d = document.createElement("div"); d.id = "__rec_sync"; d.style.cssText = "position:fixed;inset:0;z-index:2147483647;background:#000"; document.documentElement.appendChild(d); }).catch(() => {});
    await page.waitForTimeout(80);
    const at = Date.now();
    await page.waitForTimeout(520);
    await page.evaluate(() => document.getElementById("__rec_sync")?.remove()).catch(() => {});
    return at;
  };
  await page.goto("about:blank");
  const w0 = await flash();
  const t0 = w0;
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const marks = [];
  const mark = {
    start: () => { marks.push({ t: Date.now(), f: 1 }); },
    cut: () => { marks.push({ t: Date.now(), f: 0 }); },
    speed: async (f, label) => {
      const now = Date.now();
      // A new change cancels what is left of the previous ramp.
      while (marks.length && marks[marks.length - 1].t > now) marks.pop();
      const prev = marks.length ? marks[marks.length - 1].f : 1;
      if (prev > 0 && f > 0 && prev !== f) {
        // Ramp through intermediate speeds so the change feels like an ease, not a jump.
        for (let k = 1; k <= 4; k++) marks.push({ t: now + (k - 1) * 180, f: prev + ((f - prev) * k) / 4 });
      } else marks.push({ t: now, f });
    },
  };
  try { await clip.run(page, mark); } catch (e) { await page.screenshot({ path: `/private/tmp/claude-501/s/589151173035/scratchpad/rec/fail-${clip.id}.png` }); throw e; }
  const end = Date.now();
  profile = await context.storageState();
  const video = page.video();
  await page.waitForTimeout(300);
  const w1 = await flash();
  await page.waitForTimeout(300);
  await context.close();
  const raw = await video.path();
  const bd = execFileSync("sh", ["-c", `ffmpeg -hide_banner -i "${raw}" -vf blackdetect=d=0.25:pix_th=0.05 -an -f null - 2>&1 | grep -o "black_start:[0-9.]*" | cut -d: -f2`]).toString().trim().split("\n").map(Number);
  if (bd.length < 2) throw new Error("sin marcas de sincronía en " + raw);
  const b0 = bd[0] + 0.08, b1 = bd[bd.length - 1] + 0.08;
  const k = (b1 - b0) / ((w1 - w0) / 1000);
  const at = (w) => b0 + ((w - w0) / 1000) * k;
  marks.sort((a, b) => a.t - b.t);
  const segs = marks.map((m, i) => ({ a: at(m.t), b: at(marks[i + 1]?.t ?? end), f: m.f })).filter((s) => s.f > 0 && s.b - s.a > 0.04);
  const rawDur = b1, shift = b0;
  console.error(`${clip.id}: sync ${shift.toFixed(2)}..${rawDur.toFixed(2)} s, clock ratio ${k.toFixed(3)}`);
  const seconds = segs.reduce((n, s) => n + (s.b - s.a) / s.f, 0);
  return { raw, segs, seconds, errors };
}

function encode(raw, segs, name) {
  const base = join(clipsDir, name);
  const parts = segs.map((s, i) => `[0:v]trim=start=${s.a.toFixed(3)}:end=${s.b.toFixed(3)},setpts=(PTS-STARTPTS)/${s.f}[v${i}]`);
  const filter = parts.join(";") + ";" + segs.map((_, i) => `[v${i}]`).join("") + `concat=n=${segs.length}:v=1:a=0,scale=${SIZE.width}:${SIZE.height}:flags=lanczos,fps=25[out]`;
  const common = ["-y", "-loglevel", "error", "-i", raw, "-filter_complex", filter, "-map", "[out]", "-an"];
  execFileSync("ffmpeg", [...common, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "38", "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", base + ".webm"]);
  execFileSync("ffmpeg", [...common, "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", base + ".mp4"]);
  const mb = (f) => (statSync(f).size / 1e6).toFixed(2);
  return `webm ${mb(base + ".webm")} MB, mp4 ${mb(base + ".mp4")} MB`;
}

// Types like a person, sped up by the caller when it is long.
async function typeInto(page, locator, text, delay = 28) {
  await click(page, locator);
  await locator.pressSequentially(text, { delay });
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


// Where a project's dot is on screen: deck.gl draws the points over the map, so ask its picker
// (a grid around the camera's centre) for the object with that name. Returns page coordinates.
async function findMarker(page, name) {
  const canvas = await page.getByTestId("chile-map-canvas").boundingBox();
  const hit = await page.evaluate((nm) => {
    const m = window.__recMap;
    const ctl = (m._controls || []).find((c) => c && (c._deck || c.deck));
    const deck = ctl && (ctl._deck || ctl.deck);
    if (!deck) return null;
    const cx = m.getCanvas().clientWidth / 2, cy = m.getCanvas().clientHeight / 2;
    for (let r = 0; r <= 200; r += 4) {
      for (let a = 0; a < 360; a += r === 0 ? 360 : 12) {
        const x = cx + r * Math.cos((a * Math.PI) / 180), y = cy + r * Math.sin((a * Math.PI) / 180);
        const info = deck.pickObject({ x, y, radius: 2 });
        const o = info && info.object;
        const n = o && (o.name || (o.properties && o.properties.name));
        if (n === nm) return { x, y };
      }
    }
    return null;
  }, name);
  if (!hit) throw new Error("no encontré el punto de " + name);
  return { x: canvas.x + hit.x, y: canvas.y + hit.y };
}

// ---- clip 1: the map -------------------------------------------------------------------------

async function recordMapa(page, mark) {
  await page.goto(`${web}/?screen=mapa`);
  await page.getByText(/\d+ proyectos/).first().waitFor({ timeout: 30000 });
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
  await humanMove(page, 900, 400);
  await page.waitForFunction(() => window.__recMap && window.__recMap.loaded());
  // Frame Chile before the clip starts (no globe, no ocean).
  await page.evaluate(() => { window.__recMap.jumpTo({ center: [-70.6, -30.5], zoom: 4.6, pitch: 0, bearing: 0 }); });
  await page.waitForTimeout(3500);
  mark.start();
  await cap(page, "Todos los proyectos del SEIA, en un mapa", "Mapa");
  await page.waitForTimeout(900);
  const select = page.locator("select").first();
  await spot(page, select);
  await glide(page, select);
  const value = await select.evaluate((s) => [...s.options].find((o) => o.text.startsWith("b.1) Líneas de transmisión")).value);
  await select.selectOption(value);
  await cap(page, "Filtras por tipo: líneas de transmisión", "Mapa");
  await page.waitForTimeout(1000);
  await humanMove(page, 760, 380);
  await cap(page, "Vuelas a Kimal - Lo Aguirre: 1.500 km, 5 regiones", "Mapa");
  await page.evaluate((c) => { window.__recMap.flyTo({ center: c, zoom: 11.5, pitch: 0, bearing: 0, speed: 2.2, curve: 1.5, essential: true }); }, KIMAL.lnglat);
  await page.waitForFunction(() => !window.__recMap.isMoving(), null, { timeout: 20000 });
  await page.waitForTimeout(500);
  // Kimal's own marker: the rendered point nearest the camera's centre.
  const pt = await page.evaluate((c) => {
    const m = window.__recMap; const at = m.project(c);
    const fs = m.queryRenderedFeatures([[at.x - 160, at.y - 160], [at.x + 160, at.y + 160]]).filter((f) => f.geometry && f.geometry.type === "Point");
    let best = at, d = Infinity;
    for (const f of fs) { const p = m.project(f.geometry.coordinates); const dd = Math.hypot(p.x - at.x, p.y - at.y); if (dd < d) { d = dd; best = p; } }
    return { x: best.x, y: best.y };
  }, KIMAL.lnglat);
  const canvas = await page.getByTestId("chile-map-canvas").boundingBox();
  await humanMove(page, canvas.x + pt.x, canvas.y + pt.y);
  await page.waitForTimeout(350);
  await page.mouse.click(canvas.x + pt.x, canvas.y + pt.y);
  await page.getByText(KIMAL.name).first().waitFor();
  await cap(page, "Su ficha: etapa, plazos y fuentes del expediente", "Mapa");
  // The ficha fetches the expediente from e-SEIA; wait for it to land (capped).
  await page.waitForFunction(() => !document.body.innerText.includes("Trayendo el expediente"), null, { timeout: 25000 }).catch(() => {});
  await page.waitForTimeout(900);
  const ficha = page.getByRole("region", { name: "Ficha del proyecto" });
  await spot(page, ficha);
  await glide(page, ficha);
  await page.waitForTimeout(2000);
}

// ---- intro: the map, then a slow flight into Kimal (the opener of the 90 s demo) -------------

async function recordIntro(page, mark) {
  await page.goto(`${web}/?screen=mapa`);
  await page.getByText(/\d+ proyectos/).first().waitFor({ timeout: 30000 });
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
  await humanMove(page, 700, 330);
  await page.waitForFunction(() => window.__recMap && window.__recMap.loaded());
  await page.evaluate(() => { window.__recMap.jumpTo({ center: [-74.2, -31.5], zoom: 4.5, pitch: 0, bearing: 0 }); });
  await page.waitForTimeout(3500);
  mark.start();
  // A slow drift first, so the opening frame is already moving.
  await page.evaluate(() => { window.__recMap.easeTo({ center: [-73.4, -28.5], zoom: 4.85, duration: 1500, easing: (t) => t * (2 - t) }); });
  await page.waitForTimeout(1300);
  await page.evaluate((c) => { window.__recMap.flyTo({ center: c, zoom: 11.2, pitch: 0, bearing: 0, speed: 1.5, curve: 1.45, essential: true }); }, KIMAL.lnglat);
  await humanMove(page, 560, 300);
  // Mark the cut point: the camera has landed; the reach for the marker starts at once.
  await page.waitForFunction(() => !window.__recMap.isMoving(), null, { timeout: 20000 });
  const pt = await page.evaluate((c) => {
    const m = window.__recMap; const at = m.project(c);
    const fs = m.queryRenderedFeatures([[at.x - 160, at.y - 160], [at.x + 160, at.y + 160]]).filter((f) => f.geometry && f.geometry.type === "Point");
    let best = at, d = Infinity;
    for (const f of fs) { const p = m.project(f.geometry.coordinates); const dd = Math.hypot(p.x - at.x, p.y - at.y); if (dd < d) { d = dd; best = p; } }
    return { x: best.x, y: best.y };
  }, KIMAL.lnglat);
  const canvas = await page.getByTestId("chile-map-canvas").boundingBox();
  await humanMove(page, canvas.x + pt.x, canvas.y + pt.y);
  await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up();
  await page.getByText(KIMAL.name).first().waitFor();
  await page.waitForTimeout(300);
  const ficha = page.getByRole("region", { name: "Ficha del proyecto" });
  await spot(page, ficha);
  await page.waitForTimeout(1500);
}

// ---- clip 2: the titular's pre-filing review ("Nuevo ingreso") -----------------------------

async function recordIngreso(page, mark) {
  await page.goto(`${web}/?screen=nuevo-ingreso&rol=titular`);
  const review = page.getByRole("button", { name: "Revisar con el agente" });
  await review.waitFor();
  await scrollTo(page, review, "center");
  await page.waitForTimeout(1500);
  mark.start();
  await cap(page, "Antes de presentar, un agente revisa tu DIA", "Titular · Nuevo ingreso");
  await page.waitForTimeout(1300);
  await spot(page, review);
  await page.waitForTimeout(500);
  await click(page, review);
  await page.waitForTimeout(1800);
  await cap(page, "Capítulo por capítulo, contra lo que el SEA pidió a proyectos parecidos", "Titular · Nuevo ingreso");
  await mark.speed(5);
  await page.waitForFunction(() => !document.body.innerText.includes("Faltan revisar") && !document.body.innerText.includes("Leyendo el capítulo") && document.querySelectorAll("li.hif-ingreso-card").length > 40, null, { timeout: 120000 });
  await mark.speed(1);
  const card = page.locator("li.hif-ingreso-card[data-status=no_encontrado]").first();
  await scrollTo(page, card, "center");
  await cap(page, "Lo que falta, y lo que el SEA pidió a un data center similar", "Titular · Nuevo ingreso");
  await spot(page, card.locator(".hif-ingreso-card__advice"));
  await glide(page, card.locator(".hif-ingreso-card__advice"));
  await page.waitForTimeout(2300);
  await spot(page, card.locator("blockquote"));
  await glide(page, card.locator("blockquote"));
  await page.waitForTimeout(2300);
  await cap(page, "Respondes cada tema: lo corregiste o no aplica", "Titular · Nuevo ingreso");
  await click(page, card.getByRole("button", { name: "Lo corregí" }));
  await page.waitForTimeout(900);
  const other = page.locator("li.hif-ingreso-card[data-status=no_encontrado]", { hasText: "techos verdes" }).first();
  if (await other.count()) {
    await scrollTo(page, other, "center");
    await click(page, other.getByRole("button", { name: "No aplica" }));
    await page.waitForTimeout(900);
  }
  await mark.speed(10);
  for (let i = 0; i < 30; i++) {
    const next = page.locator("li.hif-ingreso-card[data-status=no_encontrado]").first();
    if (!(await next.count())) break;
    const text = await next.locator(".hif-ingreso-card__advice").innerText();
    await scrollTo(page, next, "center");
    await click(page, next.getByRole("button", { name: /techos verdes/.test(text) ? "No aplica" : "Lo corregí" }));
    await page.waitForTimeout(250);
  }
  const submit = page.getByRole("button", { name: "Presentar al SEA" });
  await scrollTo(page, submit, "center");
  await mark.speed(1);
  await cap(page, "Presentas con tu autorrevisión adjunta", "Titular · Nuevo ingreso");
  await page.waitForTimeout(800);
  await spot(page, submit);
  await click(page, submit);
  const sent = page.getByText("Ingreso enviado con tu autorrevisión adjunta.");
  await sent.waitFor();
  await page.waitForTimeout(400);
  await spot(page, sent);
  await page.waitForTimeout(2600);
}

// ---- clip 3: the evaluador's agent review ("Guía de revisión") ------------------------------

async function recordGuia(page, mark) {
  await page.goto(`${web}/?screen=guia-revision&rol=evaluador`);
  const review = page.getByRole("button", { name: "Revisar con el agente" });
  await review.waitFor();
  await page.waitForTimeout(1200);
  mark.start();
  await cap(page, "Llega el ingreso, con la autorrevisión del titular", "Evaluador · Guía de revisión");
  await page.waitForTimeout(900);
  const declared = page.getByText(/Declarado por el titular \(no verificado\)/).first();
  if (await declared.count()) { await spot(page, declared); await glide(page, declared); }
  await page.waitForTimeout(2000);
  await scrollTo(page, review, "center");
  await cap(page, "El agente prepara un borrador de ICSARA", "Evaluador · Guía de revisión");
  await spot(page, review);
  await page.waitForTimeout(500);
  await click(page, review);
  await page.waitForTimeout(1200);
  await mark.speed(6);
  await page.waitForFunction(() => [...document.querySelectorAll("button")].filter((b) => b.textContent === "Incluir en el ICSARA").length >= 8 && !document.querySelector(".hif-agent-review button[aria-busy='true'], .hif-agent-review [data-loading='true']"), null, { timeout: 120000 });
  await page.waitForTimeout(2500);
  await mark.speed(1);
  const first = page.locator("li.hif-agent-review__card").first();
  await scrollTo(page, first, "center");
  await cap(page, "Cada observación propuesta cita su precedente", "Evaluador · Guía de revisión");
  await first.locator("details summary").first().click().catch(() => {});
  await page.waitForTimeout(400);
  await spot(page, first.locator("details").first());
  await page.waitForTimeout(2200);
  await cap(page, "Tú decides: incluir, editar o descartar", "Evaluador · Guía de revisión");
  await click(page, first.getByRole("button", { name: "Incluir en el ICSARA" }));
  await page.waitForTimeout(900);
  const second = page.locator("li.hif-agent-review__card[data-state=propuesta]").first();
  await scrollTo(page, second, "center");
  await click(page, second.getByRole("button", { name: "Editar" }));
  const box = page.getByLabel("Texto de la observación");
  await box.waitFor();
  await box.evaluate((el) => { el.setSelectionRange(el.value.length, el.value.length); el.focus(); });
  await mark.speed(3);
  await box.pressSequentially(" Indique además la frecuencia de humectación y el medio de verificación de la medida.", { delay: 26 });
  await mark.speed(1);
  const save = page.getByRole("button", { name: "Guardar" });
  await scrollTo(page, save, "center");
  await click(page, save);
  await page.waitForTimeout(700);
  await click(page, page.locator("li.hif-agent-review__card[data-state=propuesta]").first().getByRole("button", { name: "Incluir en el ICSARA" }));
  await page.waitForTimeout(800);
  const third = page.locator("li.hif-agent-review__card[data-state=propuesta]").first();
  await scrollTo(page, third, "center");
  await click(page, third.getByRole("button", { name: "Descartar" }));
  await page.waitForTimeout(700);
  await click(page, page.locator("li.hif-agent-review__card[data-state=propuesta]").first().getByRole("button", { name: "Incluir en el ICSARA" }));
  await page.waitForTimeout(700);
  const summary = page.getByRole("region", { name: "Borrador del ICSARA" });
  await scrollTo(page, summary, "center");
  await cap(page, "Copias el borrador: el ICSARA lo emite el evaluador", "Evaluador · Guía de revisión");
  await spot(page, summary);
  await page.waitForTimeout(900);
  await click(page, summary.getByRole("button", { name: "Copiar borrador del ICSARA" }));
  await summary.getByRole("button", { name: "Copiado" }).waitFor();
  await page.waitForTimeout(2600);
}

// ---- clip 4: one simulation taken forward by its three actors (the role switch) --------------

async function switchTo(page, role, text) {
  const group = page.getByRole("group", { name: "Ver como" });
  await cap(page, text, role);
  await spot(page, group);
  await page.waitForTimeout(600);
  await click(page, group.getByRole("button", { name: role, exact: true }));
  await page.waitForTimeout(1000);
}

async function recordRecorrido(page, mark) {
  await page.goto(`${web}/?screen=vecino&rol=vecino&caso=${caseId}`);
  await page.getByText("¿En qué va?").first().waitFor();
  await click(page, page.getByRole("tab", { name: "Participa" }));
  const form = page.getByRole("form", { name: /Observación para/ });
  await form.waitFor();
  await scrollTo(page, form.getByLabel("¿Qué te preocupa?"), "start");
  await page.waitForTimeout(1000);
  mark.start();
  await cap(page, "El vecino observa en la participación ciudadana", "Vecino");
  await mark.speed(5);
  await typeInto(page, form.getByLabel("¿Qué te preocupa?"), "el polvo y el ruido de las faenas", 20);
  await typeInto(page, form.getByLabel("¿Dónde?"), "Tiltil, junto a la escuela", 20);
  await typeInto(page, form.getByLabel("¿Qué parte del proyecto?"), "los caminos de acceso a las torres", 20);
  await typeInto(page, form.getByLabel("¿Qué le pides al SEA?"), "que exija humectación y horarios en los caminos", 20);
  await scrollTo(page, form.getByLabel("Tu observación"), "center");
  await mark.speed(1);
  await spot(page, form.getByLabel("Tu observación"));
  await page.waitForTimeout(1600);
  await mark.speed(4);
  for (const cb of await form.locator("input[type=checkbox]").all()) await click(page, cb);
  await mark.speed(1);
  await click(page, form.getByRole("button", { name: "Enviar observación" }));
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  await page.waitForTimeout(500);
  await click(page, dialog.getByRole("button", { name: "Enviar", exact: true }));
  await dialog.waitFor({ state: "detached" });
  await page.getByText("1 observación enviada").first().waitFor();
  await page.waitForTimeout(900);
  await switchTo(page, "Evaluador", "El SEA recibe la observación y pregunta al titular (ICSARA)");
  await page.getByText("Qué puedes hacer ahora").waitFor();
  await click(page, page.getByRole("tab", { name: "Observaciones" }));
  const received = page.getByText(/1 observación ciudadana/).first();
  await received.waitFor();
  await spot(page, received);
  await glide(page, received);
  await page.waitForTimeout(2200);
  await click(page, page.getByRole("tab", { name: "Ahora te toca" }));
  await page.waitForTimeout(400);
  await move(page, "Emitir ICSARA");
  await page.waitForTimeout(700);
  await switchTo(page, "Titular", "El titular responde el ICSARA real y presenta su Adenda");
  await click(page, page.getByRole("tab", { name: "Preguntas del SEA (ICSARA)" }));
  await page.getByText(/Respondiste 0 de \d+/).waitFor();
  const bar = page.getByRole("region", { name: "Presentar la Adenda" });
  await bar.locator("input[type=file]").setInputFiles({ name: "adenda-kimal.pdf", mimeType: "application/pdf", buffer: tinyPdf() });
  const box = page.getByRole("textbox", { name: /Tu respuesta a la observación/ }).first();
  await scrollTo(page, box, "center");
  await page.waitForTimeout(600);
  await mark.speed(5);
  await typeInto(page, box, "Se complementa lo solicitado. El Anexo 1-10 actualizado incorpora el umbral de volumen de escorrentía de la estructura 50.", 18);
  await page.getByText("Guardado").first().waitFor({ timeout: 15000 });
  await mark.speed(1);
  await click(page, bar.getByRole("button", { name: "Presentar la Adenda" }));
  await page.getByText(/Ya presentaste la Adenda|Adenda presentada/).first().waitFor({ timeout: 20000 });
  await page.waitForTimeout(800);
  await switchTo(page, "Evaluador", "El ICE no se emite con la participación ciudadana abierta");
  await page.getByText("Qué puedes hacer ahora").waitFor();
  const refused = page.getByText(/Falta acreditar: que se cierre la participación ciudadana/).first();
  await scrollTo(page, refused, "center");
  await spot(page, refused);
  await glide(page, refused);
  await page.waitForTimeout(2000);
  await cap(page, "Simulación: adelantamos el reloj al cierre legal de la participación", "Evaluador");
  await move(page, "Cerrar participación ciudadana");
  await page.waitForTimeout(500);
  const ice = page.getByRole("button", { name: "Emitir ICE", exact: true }).first();
  await scrollTo(page, ice, "center");
  await cap(page, "Ahora sí: el SEA emite el ICE", "Evaluador");
  await move(page, "Emitir ICE");
  await page.waitForTimeout(1200);
  const stepper = page.getByText("¿En qué va?").first();
  await scrollTo(page, stepper, "start");
  await page.evaluate(() => window.scrollBy({ top: -60, behavior: "smooth" }));
  await cap(page, "Un expediente, tres actores, cada paso con su fundamento legal", "Territoria");
  await page.waitForTimeout(900);
  await spot(page, page.getByText("Informe final (ICE)").first());
  await page.waitForTimeout(3200);
}

// ---- clip 5: the real expediente, read-only -------------------------------------------------

async function recordReal(page, mark) {
  await page.goto(`${web}/?screen=evaluador&rol=evaluador&caso=${replayId}`);
  await page.getByText("Este es el expediente real").waitFor();
  await page.waitForTimeout(1500);
  await scrollTo(page, page.getByText("¿En qué va?").first(), "start");
  await page.waitForTimeout(600);
  mark.start();
  await cap(page, "El expediente real de Kimal, reconstruido desde el SEIA", "Expediente real");
  await page.waitForTimeout(1200);
  const days = page.getByText("DÍAS EN EVALUACIÓN AMBIENTAL", { exact: false }).first();
  await cap(page, "744 días corridos en evaluación, con las suspensiones pedidas por el titular", "Expediente real");
  await spot(page, days.locator("xpath=.."));
  await glide(page, days);
  await page.waitForTimeout(2800);
  await click(page, page.getByRole("tab", { name: "Historia" }));
  await page.waitForTimeout(500);
  const after = page.getByText("Después de la RCA", { exact: false }).nth(1);
  await scrollTo(page, page.getByRole("tabpanel").first(), "start");
  await cap(page, "315 pasos, cada uno con su norma: hasta las reclamaciones ciudadanas", "Expediente real");
  await spot(page, page.getByText("Presentar recurso de reclamación").first());
  await page.waitForTimeout(2800);
  await click(page, page.getByRole("tab", { name: "Observaciones" }));
  await page.getByText(/346 observaciones cargadas/).first().waitFor();
  await page.waitForTimeout(400);
  await scrollTo(page, page.getByRole("tabpanel").first(), "start");
  await cap(page, "Las 346 observaciones del ICSARA real, con su texto", "Expediente real");
  await page.waitForTimeout(1500);
  const first = page.getByText(/^Observación N° \d+/).first();
  await glide(page, first);
  await page.waitForTimeout(2600);
}


// ---- the journey: one continuous take, the role switch is the transition ---------------------
// The titular files a DIA with the agent's review, the evaluador reviews it with the agent, the
// vecino writes an observation (guided by four questions; no model behind it). ~90 s, no cuts.

async function switchRole(page, role) {
  const group = page.getByRole("group", { name: "Ver como" });
  await spot(page, group);
  await page.waitForTimeout(350);
  await click(page, group.getByRole("button", { name: role, exact: true }));
  await page.waitForTimeout(700);
}

async function recordJourney(page, mark) {
  await page.goto(`${web}/?screen=titular&rol=titular`);
  await page.evaluate(() => { for (const k of Object.keys(localStorage)) if (k.startsWith("hif.precedentes.")) localStorage.removeItem(k); });
  await page.reload();
  const nuevo = page.getByRole("link", { name: "Nuevo ingreso" }).first();
  await nuevo.waitFor();
  await page.waitForTimeout(800);
  mark.start();
  // Titular: their projects, then a new filing.
  await humanMove(page, 520, 260);
  await click(page, nuevo);
  const review = page.getByRole("button", { name: "Revisar con el agente" });
  await review.waitFor();
  await page.waitForTimeout(500);
  await scrollTo(page, review, "center");
  await spot(page, review);
  await page.waitForTimeout(300);
  await click(page, review);
  await page.waitForTimeout(2200);
  await mark.speed(5);
  await page.waitForFunction(() => !document.body.innerText.includes("Faltan revisar") && !document.body.innerText.includes("Leyendo el capítulo") && document.querySelectorAll("li.hif-ingreso-card").length > 40, null, { timeout: 120000 });
  await mark.speed(1);
  const finding = page.locator("li.hif-ingreso-card[data-status=no_encontrado]").first();
  await scrollTo(page, finding, "center");
  await spot(page, finding.locator(".hif-ingreso-card__advice"));
  await glide(page, finding.locator(".hif-ingreso-card__advice"));
  await page.waitForTimeout(2600);
  await spot(page, finding.locator("blockquote"));
  await glide(page, finding.locator("blockquote"));
  await page.waitForTimeout(2600);
  await click(page, finding.getByRole("button", { name: "Lo corregí" }));
  await page.waitForTimeout(700);
  const na = page.locator("li.hif-ingreso-card[data-status=no_encontrado]", { hasText: "techos verdes" }).first();
  if (await na.count()) { await scrollTo(page, na, "center"); await click(page, na.getByRole("button", { name: "No aplica" })); await page.waitForTimeout(600); }
  await mark.speed(12);
  for (let i = 0; i < 30; i++) {
    const next = page.locator("li.hif-ingreso-card[data-status=no_encontrado]").first();
    if (!(await next.count())) break;
    await scrollTo(page, next, "center");
    await click(page, next.getByRole("button", { name: "Lo corregí" }));
    await page.waitForTimeout(150);
  }
  const submit = page.getByRole("button", { name: "Presentar al SEA" });
  await scrollTo(page, submit, "center");
  await mark.speed(1);
  await spot(page, submit);
  await page.waitForTimeout(300);
  await click(page, submit);
  const sent = page.getByText("Ingreso enviado con tu autorrevisión adjunta.");
  await sent.waitFor();
  await spot(page, sent);
  await page.waitForTimeout(2400);

  // Evaluador: the same filing, reviewed with the agent.
  await switchRole(page, "Evaluador");
  const guide = page.getByRole("link", { name: "Guía de revisión" }).first();
  await guide.waitFor();
  await click(page, guide);
  const review2 = page.getByRole("button", { name: "Revisar con el agente" });
  await review2.waitFor();
  await page.waitForTimeout(400);
  const declared = page.getByText(/Declarado por el titular \(no verificado\)/).first();
  if (await declared.count()) { await spot(page, declared); await glide(page, declared); await page.waitForTimeout(1500); }
  await scrollTo(page, review2, "center");
  await spot(page, review2);
  await page.waitForTimeout(300);
  await click(page, review2);
  await page.waitForTimeout(1800);
  await mark.speed(5);
  await page.waitForFunction(() => [...document.querySelectorAll("button")].filter((b) => b.textContent === "Incluir en el ICSARA").length >= 8, null, { timeout: 120000 });
  await page.waitForTimeout(1500);
  await mark.speed(1);
  const first = page.locator("li.hif-agent-review__card").first();
  await scrollTo(page, first, "center");
  await first.locator("details summary").first().click().catch(() => {});
  await spot(page, first);
  await page.waitForTimeout(2800);
  await click(page, first.getByRole("button", { name: "Incluir en el ICSARA" }));
  await page.waitForTimeout(600);
  const second = page.locator("li.hif-agent-review__card[data-state=propuesta]").first();
  await scrollTo(page, second, "center");
  await click(page, second.getByRole("button", { name: "Editar" }));
  const box = page.getByLabel("Texto de la observación");
  await box.waitFor();
  await box.evaluate((el) => { el.setSelectionRange(el.value.length, el.value.length); el.focus(); });
  await mark.speed(4);
  await box.pressSequentially(" Indique además la frecuencia de humectación y el medio de verificación.", { delay: 24 });
  await mark.speed(1);
  const save = page.getByRole("button", { name: "Guardar" });
  await scrollTo(page, save, "center");
  await click(page, save);
  await page.waitForTimeout(500);
  await click(page, page.locator("li.hif-agent-review__card[data-state=propuesta]").first().getByRole("button", { name: "Incluir en el ICSARA" }));
  await page.waitForTimeout(500);
  const summary = page.getByRole("region", { name: "Borrador del ICSARA" });
  await spot(page, summary);
  await click(page, summary.getByRole("button", { name: "Copiar borrador del ICSARA" }));
  await summary.getByRole("button", { name: "Copiado" }).waitFor();
  await page.waitForTimeout(2000);

  // Vecino: the featured project, an observation in four short answers.
  await switchRole(page, "Vecino");
  const open = page.getByRole("button", { name: "Ver el proyecto" }).or(page.getByRole("link", { name: "Ver el proyecto" })).first();
  await open.waitFor();
  await spot(page, open);
  await click(page, open);
  await page.getByText("¿En qué va?").first().waitFor();
  await page.waitForTimeout(500);
  await click(page, page.getByRole("tab", { name: "Participa" }));
  const form = page.getByRole("form", { name: /Observación para/ });
  await form.waitFor();
  await scrollTo(page, form.getByLabel("¿Qué te preocupa?"), "start");
  await mark.speed(3);
  await typeInto(page, form.getByLabel("¿Qué te preocupa?"), "las torres pasan a metros de las casas", 18);
  await typeInto(page, form.getByLabel("¿Dónde?"), "Tiltil, junto a la escuela y las parcelas", 18);
  await typeInto(page, form.getByLabel("¿Qué parte del proyecto?"), "el trazado de la línea y sus caminos", 18);
  await typeInto(page, form.getByLabel("¿Qué le pides al SEA?"), "que mida el ruido en las casas", 18);
  await mark.speed(1);
  const text = form.getByLabel("Tu observación");
  await scrollTo(page, text, "center");
  await spot(page, text);
  await page.waitForTimeout(3000);
  await mark.speed(4);
  for (const cb of await form.locator("input[type=checkbox]").all()) await click(page, cb);
  await mark.speed(1);
  await click(page, form.getByRole("button", { name: "Enviar observación" }));
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  await dialog.evaluate((d) => d.scrollIntoView({ block: "center" })).catch(() => {});
  await page.waitForTimeout(700);
  await click(page, dialog.getByRole("button", { name: "Enviar", exact: true }));
  await dialog.waitFor({ state: "detached" });
  const done = page.getByText("1 observación enviada").first();
  await done.waitFor();
  const receipt = page.getByText(/Comprobante N\.?º? ?\d+|Qué pasa ahora/).first();
  if (await receipt.count()) { await scrollTo(page, receipt, "center"); await spot(page, receipt); }
  await page.waitForTimeout(3600);
}

// ---- main --------------------------------------------------------------------------------

mkdirSync(clipsDir, { recursive: true });
const tmp = mkdtempSync(join(tmpdir(), "pitch-rec-"));
const browser = await chromium.launch({ channel: "chrome", headless: true });
const done = [];
try {
  for (const clip of CLIPS) {
    if (only.length && !only.includes(clip.id)) continue;
    const r = await record(browser, clip, tmp);
    if (r.errors.length) console.warn(`${clip.id}: errores en la página:\n  ` + r.errors.join("\n  "));
    console.log(`${clip.id}: ${r.seconds.toFixed(1)} s, ` + encode(r.raw, r.segs, clip.id));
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
