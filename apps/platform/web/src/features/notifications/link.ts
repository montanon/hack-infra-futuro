/**
 * Where a notice's `action_url` opens in this app. The server writes the reader's own screen
 * (`/?screen=titular&caso=7`); a notice stored before that (`/casos/{id}`) opens on `home`, the
 * reader's role screen.
 */
export function appHref(actionUrl: string, home: string): string {
  const id = /^\/casos\/(\d+)$/.exec(actionUrl)?.[1];
  if (id !== undefined) return `?screen=${home}&caso=${id}`;
  // Only a path in this app: never another site or a javascript: URL.
  return actionUrl.startsWith("/") && !actionUrl.startsWith("//") ? actionUrl : "?";
}

/** The badge's text: hidden at 0, "9+" above 9. */
export function badgeText(unread: number): string | null {
  if (unread <= 0) return null;
  return unread > 9 ? "9+" : String(unread);
}
