// Where to go once sign-in completes. Cognito sends the browser back to the site's root, so the
// screen asked for before signing in is kept in this tab's sessionStorage across the round trip.
const KEY = "hif.ingresar.return";

/** Remembers the screen to resume after sign-in; "" means the role's own home. */
export function rememberReturn(screenId: string): void {
  sessionStorage.setItem(KEY, screenId);
}

/** Keeps an earlier deep link if one is waiting; otherwise the role's home. */
export function rememberReturnUnlessSet(): void {
  if (sessionStorage.getItem(KEY) === null) rememberReturn("");
}

/** The pending return, once: null when no sign-in is under way. */
export function takeReturn(): string | null {
  const value = sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);
  return value;
}
