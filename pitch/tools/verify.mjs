// Headless verification of the deck. For each viewport and origin (file:// and http://127.0.0.1):
// seeks every scene to key frames, screenshots them, checks overflow, collects console errors and
// external requests, then walks the whole deck automatically and with reduced motion.
// Usage: node verify.mjs [--viewport 1920x1080]... [--scene id] [--origin file|http] [--no-walk]
// Output: ../evidence/raw/*.png (git-ignored), ../evidence/report.md, numbers.md, contact-*.jpg
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { launch, openPage } from "./lib/browser.mjs";
import { frameChecks } from "./lib/checks.mjs";
import { serve } from "./serve.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const pitch = join(here, "..");
const evidence = join(pitch, "evidence");
const args = process.argv.slice(2);
const opt = (name) => args.flatMap((a, i) => (a === name ? [args[i + 1]] : []));
const viewports = (opt("--viewport").length ? opt("--viewport") : ["1920x1080", "1366x768"]).map((v) => v.split("x").map(Number));
const only = opt("--scene")[0];
const origins = opt("--origin").length ? opt("--origin") : ["file", "http"];
const walk = !args.includes("--no-walk");
const fixture = opt("--demo-fixture")[0]; // optional: JS file that defines Pitch.demos, for testing the demo slide

mkdirSync(join(evidence, "raw"), { recursive: true });
const server = origins.includes("http") ? await serve(8765) : null;
const browser = await launch();
const rows = [], problems = [], numbers = {}, shots = {};
let totalErr = 0, totalExt = 0, totalOverflow = 0, totalOverlap = 0;

function urlFor(origin, query) {
  const base = origin === "file" ? pathToFileURL(join(pitch, "index.html")).href : "http://127.0.0.1:8765/index.html";
  return base + "?" + query;
}
const demoRoute = async (context) => {
  if (!fixture) return;
  await context.route(/demos\/manifest\.js$/, (r) => r.fulfill({ contentType: "text/javascript", body: readFileSync(fixture, "utf8") }));
};

for (const [w, h] of viewports) {
  for (const origin of origins) {
    const tag = `${w}x${h}-${origin}`;
    const { page, context, log } = await openPage(browser, { width: w, height: h, url: urlFor(origin, "paused=1&motion=full") });
    await demoRoute(context);
    if (fixture) await page.reload();
    await page.waitForFunction(() => window.Pitch && Pitch.state());
    const scenes = await page.evaluate(() => Pitch.debug.scenes());
    for (const s of scenes.filter((x) => !only || x.id === only)) {
      const length = await page.evaluate(async (id) => { await Pitch.debug.seek(id, 0); return Pitch.current().tl.length; }, s.id);
      const times = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(f * length)).concat(s.beats.map((b) => b.atMs));
      for (const t of [...new Set(times)].sort((a, b) => a - b)) {
        await page.evaluate(([id, ms]) => Pitch.debug.seek(id, ms), [s.id, t]);
        await page.waitForTimeout(60);
        const file = `${tag}-${s.id}-${String(t).padStart(5, "0")}.png`;
        await page.screenshot({ path: join(evidence, "raw", file) });
        (shots[tag] ||= []).push({ file, scene: s.id, last: t === length });
        const c = await page.evaluate(frameChecks, t === length);
        c.overflow.forEach((m) => problems.push(`${tag} ${s.id}@${t}: fuera del escenario: ${m}`));
        c.overlap.forEach((m) => problems.push(`${tag} ${s.id}@${t}: texto superpuesto: ${m}`));
        totalOverflow += c.overflow.length; totalOverlap += c.overlap.length;
        if (t === length && tag.startsWith(`${viewports[0].join("x")}-${origins[0]}`)) numbers[s.id] = c.numbers;
      }
    }
    let walkInfo = "no ejecutado";
    if (walk) {
      const wp = await openPage(browser, { width: w, height: h, url: urlFor(origin, "auto=1&speed=8&motion=full") });
      await demoRoute(wp.context);
      if (fixture) await wp.page.reload();
      const t0 = Date.now();
      await wp.page.waitForFunction(() => { const s = Pitch.state(); return s.index === s.total - 1 && !s.playing && s.t >= s.length - 1; }, null, { timeout: 120000 });
      const ms = Date.now() - t0;
      walkInfo = `recorrido automático a velocidad 8: ${(ms / 1000).toFixed(1)} s (≈ ${((ms * 8) / 1000).toFixed(0)} s a velocidad 1)`;
      log.errors.push(...wp.log.errors); log.pageErrors.push(...wp.log.pageErrors); log.external.push(...wp.log.external); log.failed.push(...wp.log.failed);
      await wp.context.close();
      const rp = await openPage(browser, { width: w, height: h, url: urlFor(origin, "motion=reduced") });
      await demoRoute(rp.context);
      for (let i = 0; i < 60; i++) await rp.page.evaluate(() => Pitch.next());
      const st = await rp.page.evaluate(() => Pitch.state());
      walkInfo += `; movimiento reducido: escena ${st.index + 1}/${st.total}`;
      log.errors.push(...rp.log.errors); log.pageErrors.push(...rp.log.pageErrors); log.external.push(...rp.log.external);
      await rp.context.close();
    }
    const errs = log.errors.length + log.pageErrors.length;
    totalErr += errs; totalExt += log.external.length;
    rows.push(`| ${tag} | ${scenes.length} | ${errs} | ${log.external.length} | ${log.failed.length} | ${walkInfo} |`);
    log.errors.concat(log.pageErrors, log.failed).forEach((m) => problems.push(`${tag}: ${m}`));
    log.external.forEach((m) => problems.push(`${tag}: petición externa ${m}`));
    await context.close();
  }
}
await browser.close();
if (server) server.close();

writeFileSync(join(evidence, "report.md"), [
  "# Verificación headless del pitch", "", `Generado por \`tools/verify.mjs\` el ${new Date().toISOString().slice(0, 10)}.`, "",
  "| Vista | Escenas | Errores de consola | Peticiones externas | Peticiones fallidas | Recorrido |", "|---|---|---|---|---|---|", ...rows, "",
  `Totales: ${totalErr} errores de consola, ${totalExt} peticiones externas, ${totalOverflow} textos fuera del escenario, ${totalOverlap} textos superpuestos.`, "",
  problems.length ? "## Hallazgos\n\n" + problems.slice(0, 80).map((p) => "- " + p).join("\n") : "Sin hallazgos.", ""].join("\n"));
writeFileSync(join(evidence, "numbers.md"), ["# Números visibles en el último cuadro de cada escena", "",
  "Generado por `tools/verify.mjs`; cada número debe estar en `pitch/sources.md` (ver la tabla de cobertura allí).", "",
  ...Object.entries(numbers).map(([id, n]) => `- **${id}**: ${n.join(" · ")}`), ""].join("\n"));

// Contact sheets: first, middle and last frame of each scene, 4 columns.
for (const [w, h] of viewports) {
  const tag = `${w}x${h}-${origins[0]}`;
  const list = (shots[tag] || []).filter((s, i, a) => a.findIndex((x) => x.scene === s.scene && x.file === s.file) === i);
  const tmp = join(evidence, "raw", "_contact");
  rmSync(tmp, { recursive: true, force: true }); mkdirSync(tmp, { recursive: true });
  const pick = list.filter((s) => /-(00000|\d{5})\.png$/.test(s.file));
  const byScene = {};
  pick.forEach((s) => (byScene[s.scene] ||= []).push(s));
  const chosen = Object.values(byScene).flatMap((a) => [a[0], a[Math.floor(a.length / 2)], a[a.length - 1]]);
  chosen.forEach((s, i) => cpSync(join(evidence, "raw", s.file), join(tmp, `f_${String(i + 1).padStart(3, "0")}.png`)));
  const rowsN = Math.ceil(chosen.length / 3);
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", "1", "-i", join(tmp, "f_%03d.png"), "-vf", `scale=640:360,tile=3x${rowsN}`, "-frames:v", "1", "-q:v", "4", join(evidence, `contact-${w}.jpg`)]);
  rmSync(tmp, { recursive: true, force: true });
}
console.log(readdirSync(evidence).join(" "));
console.log(`errores=${totalErr} externas=${totalExt} fuera=${totalOverflow} superpuestos=${totalOverlap}`);
process.exit(totalErr + totalExt + totalOverflow > 0 ? 1 : 0);
