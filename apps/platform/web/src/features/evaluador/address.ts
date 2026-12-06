/** A positive whole number written in digits, small enough to be exact, or null. */
export function caseNumber(raw: string): number | null {
  const digits = raw.trim();
  if (!/^\d+$/.test(digits)) return null;
  const n = Number(digits);
  return n > 0 && Number.isSafeInteger(n) ? n : null;
}

// The case on show in the address (`?caso=<id>`), so a reload or a shared link opens it again.
export function caseInAddress(): number | null {
  return caseNumber(new URLSearchParams(window.location.search).get("caso") ?? "");
}

export function putCaseInAddress(caseId: number): void {
  const url = new URL(window.location.href);
  url.searchParams.set("caso", String(caseId));
  window.history.replaceState(window.history.state, "", url);
}
