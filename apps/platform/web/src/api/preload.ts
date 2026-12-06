/**
 * Asks the browser to start downloading a third-party resource a library will request later, so the
 * library finds it already in flight or cached (HIF-247). A `<link rel="preload">`, not a fetch: the
 * browser owns it, the library's own request consumes it, and a failed preload just means the library
 * fetches as it would have anyway.
 *
 * `crossorigin="anonymous"` matches a CORS request without credentials, which is how MapLibre
 * fetches its style and TileJSON; a mismatch would download twice.
 */
export function preloadCrossOrigin(urls: readonly string[]): void {
  for (const href of urls) {
    const already = document.head.querySelector(`link[rel="preload"][href="${CSS.escape(href)}"]`);
    if (already !== null) continue;
    const link = document.createElement("link");
    link.rel = "preload";
    link.as = "fetch";
    link.crossOrigin = "anonymous";
    link.href = href;
    document.head.append(link);
  }
}
