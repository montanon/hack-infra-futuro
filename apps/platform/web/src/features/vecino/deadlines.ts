// When things happen, in sentences: pure, so the screens and their tests share them.
import { takesObservations, type ParticipationWindow } from "./data";
import { day } from "./words";

/** The next date a neighbour should know: an open window's close, else the next opening. */
export function nextDeadline(all: ParticipationWindow[]): string | null {
  const windows = all.filter((w) => takesObservations(w.kind));
  const open = windows.find((w) => w.status === "open");
  if (open !== undefined)
    return open.closes_on === null
      ? "La participación ciudadana está abierta, sin fecha de cierre informada"
      : `La participación ciudadana cierra el ${day(open.closes_on)}`;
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
      return closedDates(w);
    case "unscheduled":
      return "Aún no tiene fecha de apertura.";
  }
}

/** A closed window: when it closed, or that the SEA closed it before its last day (HIF-168). */
function closedDates(w: ParticipationWindow): string {
  const opened = w.opens_on === null ? "" : `; abrió el ${day(w.opens_on)}`;
  if (w.closed_by_sea) return `El SEA cerró esta etapa antes de su plazo${opened}.`;
  return `Cerró el ${w.closes_on === null ? "—" : day(w.closes_on)}${opened}.`;
}
