// Builds one self-contained HTML of the deck: every stylesheet, script and image (app wall, team) and the demo video inlined.
// Usage: node tools/build-single.mjs  ->  territoria-pitch.html (open it with a double click).
import { readFileSync, writeFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (p) => readFileSync(join(root, p), "utf8");
const safe = (s) => s.replace(/<\/(script|style)/gi, "<\\/$1");

let html = read("index.html");
html = html.replace(/<link rel="stylesheet" href="([^"]+)">/g, (_, p) => `<style>/* ${p} */\n${safe(read(p))}\n</style>`);

const media = {};
for (const dir of ["media/app", "media/team"]) {
  for (const f of readdirSync(join(root, dir)).filter((f) => f.endsWith(".jpg")).sort()) {
    media[`${dir}/${f}`] = "data:image/jpeg;base64," + readFileSync(join(root, dir, f)).toString("base64");
  }
}
for (const f of readdirSync(join(root, "media/video")).filter((f) => f.endsWith(".mp4")).sort()) {
  media[`media/video/${f}`] = "data:video/mp4;base64," + readFileSync(join(root, "media/video", f)).toString("base64");
}
const mediaTag = `<script>/* media */\nwindow.Pitch.media = ${JSON.stringify(media)};\n</script>`;

html = html.replace(/<script src="([^"]+)"><\/script>/g, (_, p) => {
  const tag = `<script>/* ${p} */\n${safe(read(p))}\n</script>`;
  return p === "core/pitch.js" ? tag + "\n" + mediaTag : tag;
});
if (/(?:src|href)="(?!data:|https?:)[^"]+\.(?:js|css)"/.test(html)) throw new Error("a local file was left un-inlined");

const out = join(root, "territoria-pitch.html");
writeFileSync(out, html);
console.log(`territoria-pitch.html: ${(html.length / 1e6).toFixed(1)} MB, ${Object.keys(media).length} images and videos`);
