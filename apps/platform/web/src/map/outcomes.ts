/**
 * The three outcomes a SEIA filing can reach, plus "unknown" for the few points the source
 * publishes with no icon. These are **exactly** the statuses the SEA's own map legend uses
 * (`https://seia.sea.gob.cl/mapa/`, `div#simbologia`; `scripts/map_dataset/status.py`), not a
 * taxonomy this app invented. `no_aprobado` is a bucket of 10,592 real projects that were
 * rejected, revoked, not qualified, withdrawn or not admitted — it is never shortened to
 * "Rechazado" anywhere in this app: that would misstate every project that was merely
 * withdrawn or lapsed as having been refused (AGENTS.md hard rule 10).
 */
export type Outcome = "aprobado" | "en_calificacion" | "no_aprobado" | "unknown";

/** Declared order: it drives the legend, the filter and the tie-break of a cluster's colour. */
export const OUTCOMES: readonly Outcome[] = [
  "aprobado",
  "en_calificacion",
  "no_aprobado",
  "unknown",
];

/** Short labels for the UI — honest, never a claim the bucket does not support. */
export const OUTCOME_LABELS: Record<Outcome, string> = {
  aprobado: "Aprobados",
  en_calificacion: "En calificación",
  no_aprobado: "No aprobados",
  unknown: "Sin información",
};

/** The publisher's own wording, for a reader who wants the full statement behind a short label. */
export const OUTCOME_FULL_LABELS: Record<Outcome, string> = {
  aprobado: "Proyectos aprobados",
  en_calificacion: "Proyectos en calificación",
  no_aprobado: "Proyectos rechazados, revocados, no calificados, desistidos o no admitidos",
  unknown: "El SEIA no publica un ícono de estado para este proyecto",
};

const GREEN: [number, number, number] = [63, 185, 80];
const AMBER: [number, number, number] = [230, 180, 60];
const RED: [number, number, number] = [244, 96, 84];
const GREY: [number, number, number] = [140, 150, 160];

export const OUTCOME_COLORS: Record<Outcome, [number, number, number]> = {
  aprobado: GREEN,
  en_calificacion: AMBER,
  no_aprobado: RED,
  unknown: GREY,
};

export interface OutcomeHolder {
  status: Outcome;
}

export type OutcomeTally = Record<Outcome, number>;

/** How many of these projects reached each outcome. Every outcome is present, even at zero. */
export function tallyOutcomes(projects: readonly OutcomeHolder[]): OutcomeTally {
  const tally: OutcomeTally = {
    aprobado: 0,
    en_calificacion: 0,
    no_aprobado: 0,
    unknown: 0,
  };
  for (const project of projects) tally[project.status] += 1;
  return tally;
}

/**
 * The outcome most of them reached — what an aggregate symbol is coloured by. Ties break in
 * `OUTCOMES` order so a symbol never flickers between two colours on a redraw.
 */
export function dominantOutcome(projects: readonly OutcomeHolder[]): Outcome | undefined {
  if (projects.length === 0) return undefined;
  const tally = tallyOutcomes(projects);
  return OUTCOMES.reduce((best, outcome) => (tally[outcome] > tally[best] ? outcome : best));
}
