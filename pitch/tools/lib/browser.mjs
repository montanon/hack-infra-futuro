// Headless Chrome via Playwright with an offline guard: any request to a host other than
// 127.0.0.1 / localhost is aborted and recorded.
import { chromium } from "playwright";

const LOCAL = new Set(["127.0.0.1", "localhost", ""]);

export async function launch() {
  return chromium.launch({ channel: "chrome", headless: true });
}

export async function openPage(browser, { width, height, url, init }) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  const log = { errors: [], pageErrors: [], external: [], failed: [], requests: 0 };
  await context.route(/^(https?|wss?):/i, (route) => {
    const host = new URL(route.request().url()).hostname;
    if (LOCAL.has(host)) return route.continue();
    log.external.push(route.request().url());
    return route.abort();
  });
  const page = await context.newPage();
  if (init) await page.addInitScript(init);
  page.on("console", (m) => { if (m.type() === "error") log.errors.push(m.text()); });
  page.on("pageerror", (e) => log.pageErrors.push(String(e)));
  page.on("request", () => { log.requests++; });
  page.on("requestfailed", (r) => log.failed.push(r.url() + " " + (r.failure() || {}).errorText));
  await page.goto(url);
  await page.waitForFunction(() => window.Pitch && Pitch.state && Pitch.state());
  return { page, context, log };
}
