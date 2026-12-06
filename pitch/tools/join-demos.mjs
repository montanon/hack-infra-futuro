// Joins the recorded clips into one continuous demo video (demos/territoria-demo.{mp4,webm}) with
// smooth transitions between scenes (ffmpeg xfade). Run after record-demos.mjs.
// Usage: node join-demos.mjs [--order journey | mapa,real,ingreso,guia,recorrido]
import { execFileSync } from "node:child_process";
import { statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const demos = join(here, "..", "demos");
const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const order = opt("--order", "intro,journey").split(",");
const fade = Number(opt("--fade", "0.8"));
// Exact length: holds the last frame to reach it (the deck slot is 90 s).
const length = Number(opt("--length", "90"));
// One transition per cut, in order: the camera keeps moving in one direction.
// Per cut: dive from the map into the case, crisp slides between actors, a softer break before the finale.
const KINDS = [["fade", 0.6], ["slideleft", 0.45], ["slideleft", 0.45], ["fadegrays", 0.7]];

const files = order.map((id) => join(demos, "clips", id + ".mp4"));
const durs = files.map((f) => Number(execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).toString()));
const inputs = files.flatMap((f) => ["-i", f]);
let chain = files.length === 1 ? "[0:v]null[x];" : "";
let last = "[0:v]";
let offset = 0;
for (let i = 1; i < files.length; i++) {
  const [kind, d] = KINDS[i - 1] || ["fade", fade];
  offset += durs[i - 1] - d;
  const out = i === files.length - 1 ? "[x]" : `[v${i}]`;
  chain += `${last}[${i}:v]xfade=transition=${kind}:duration=${d}:offset=${offset.toFixed(3)}${out};`;
  last = out;
}
let total = durs.reduce((a, b) => a + b, 0) - KINDS.slice(0, files.length - 1).reduce((n, k) => n + k[1], 0);
// A short fade in from white and out to white, so the video starts and ends clean in the deck.
const fit = total > length ? total / length : 1;
if (fit > 1) chain += `[x]setpts=PTS/${fit.toFixed(4)}[xf];`;
const pad = Math.max(0, length - total);
if (pad > 0) { chain += `[x]tpad=stop_mode=clone:stop_duration=${pad.toFixed(3)}[xp];`; total = length; }
if (fit > 1) total = length;
chain += `${pad > 0 ? "[xp]" : fit > 1 ? "[xf]" : "[x]"}fade=t=in:st=0:d=0.4:color=white,fade=t=out:st=${(total - 0.6).toFixed(3)}:d=0.6:color=white,format=yuv420p[out]`;
const base = join(demos, "territoria-demo");
const common = ["-y", "-loglevel", "error", ...inputs, "-filter_complex", chain, "-map", "[out]", "-an", "-r", "25", "-t", String(length)];
execFileSync("ffmpeg", [...common, "-c:v", "libx264", "-preset", "slow", "-crf", "22", "-movflags", "+faststart", base + ".mp4"]);
execFileSync("ffmpeg", [...common, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "36", "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", base + ".webm"]);
const mb = (f) => (statSync(f).size / 1e6).toFixed(1);
console.log(`territoria-demo: ${total.toFixed(1)} s (${order.join(" → ")}), mp4 ${mb(base + ".mp4")} MB, webm ${mb(base + ".webm")} MB`);
