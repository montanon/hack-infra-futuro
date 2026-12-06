/** Where a notice's `action_url` opens in this app: `/casos/{id}` is the evaluador screen on that case. */
export function appHref(actionUrl: string): string {
  const id = /^\/casos\/(\d+)$/.exec(actionUrl)?.[1];
  return id === undefined ? actionUrl : `?screen=evaluador&caso=${id}`;
}

/** The badge's text: hidden at 0, "9+" above 9. */
export function badgeText(unread: number): string | null {
  if (unread <= 0) return null;
  return unread > 9 ? "9+" : String(unread);
}
