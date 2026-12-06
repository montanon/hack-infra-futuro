// When things happen, in sentences: pure, so the screens and their tests share them.
import type { ParticipationWindow } from "./data";
import { day } from "./words";

/** The next date a neighbour should know: an open window's close, else the next opening. */
export function nextDeadline(windows: ParticipationWindow[]): string | null {
  const open = windows.find((w) => w.status === "open" && w.closes_on !== null);
  if (open?.closes_on !== undefined && open.closes_on !== null)
    return `La participación ciudadana cierra el ${day(open.closes_on)}`;
  const upcoming = windows.find((w) => w.status === "upcoming" && w.opens_on !== null);
  if (upcoming?.opens_on !== undefined && upcoming.opens_on !== null)
    return `La participación ciudadana abre el ${day(upcoming.opens_on)}`;
  return null;
}

/** When the window opens and closes, in a sentence. */
export function windowDates(w: ParticipationWindow): string {
  switch (w.status) {
    case "open":
      return w.closes_on === null
        ? "Abierta, sin fecha de cierre informada."
        : `Abierta hasta el ${day(w.closes_on)}, inclusive.`;
    case "upcoming":
      return w.opens_on === null
        ? "Aún no abre."
        : `Abre el ${day(w.opens_on)}${w.closes_on === null ? "" : ` y cierra el ${day(w.closes_on)}`}.`;
    case "closed":
      return `Cerró el ${w.closes_on === null ? "—" : day(w.closes_on)}${w.opens_on === null ? "" : `; abrió el ${day(w.opens_on)}`}.`;
    case "unscheduled":
      return "Aún no tiene fecha de apertura.";
  }
}
