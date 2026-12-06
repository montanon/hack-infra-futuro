// Where to go once sign-in completes. Cognito sends the browser back to the site's root, so the
// address asked for before signing in is kept in this tab's sessionStorage across the round trip.
const KEY = "hif.ingresar.return";
/** A sign-in not finished in this time is abandoned: its return is dropped, not resumed later. */
export const RETURN_TTL_MS = 15 * 60 * 1000;

interface Stored {
  /** The address's query and hash to resume (`?screen=…&…#…`); "" means the role's own home. */
  to: string;
  at: number;
}

/** Remembers the address to resume after sign-in; "" means the role's own home. */
export function rememberReturn(to: string, now: number = Date.now()): void {
  const stored: Stored = { to, at: now };
  sessionStorage.setItem(KEY, JSON.stringify(stored));
}

/** The current address, without the dev-only `?rol=`, as a return to resume. */
export function currentAddress(): string {
  const params = new URLSearchParams(window.location.search);
  params.delete("rol");
  return `?${params.toString()}${window.location.hash}`;
}

function read(now: number): string | null {
  const raw = sessionStorage.getItem(KEY);
  if (raw === null) return null;
  try {
    const stored = JSON.parse(raw) as Partial<Stored>;
    if (typeof stored.to !== "string" || typeof stored.at !== "number") return null;
    return now - stored.at > RETURN_TTL_MS ? null : stored.to;
  } catch {
    return null;
  }
}

/** Keeps an earlier deep link if one is waiting; otherwise the role's home. */
export function rememberReturnUnlessSet(now: number = Date.now()): void {
  if (read(now) === null) rememberReturn("", now);
}

/** The pending return, once: null when no sign-in is under way or it was abandoned too long ago. */
export function takeReturn(now: number = Date.now()): string | null {
  const value = read(now);
  sessionStorage.removeItem(KEY);
  return value;
}

/** The screen a return opens, or null for the role's home. */
export function returnScreen(to: string): string | null {
  return to === "" ? null : new URLSearchParams(to.split("#")[0]).get("screen");
}
