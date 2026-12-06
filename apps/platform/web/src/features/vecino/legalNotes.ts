// What the law says about a participation window, for the Participa tab. Every figure and article
// comes from the corpus, `.agents/skills/corpus/seia/participation.md` (confidence: official,
// last verified 2026-12-06); add nothing here that is not there.

/** The instrument, when the caller knows it; without it a note gives both rules. */
export type Instrument = "EIA" | "DIA";

/**
 * How long the law gives this kind of window. It is the legal rule, not this window's length: a
 * simulation runs its own dates (30 calendar days), shown above the note.
 */
export function durationNotes(kind: string, instrument?: Instrument): string[] {
  const both = (eia: string, dia: string) =>
    instrument === "EIA" ? [eia] : instrument === "DIA" ? [dia] : [eia, dia];
  switch (kind) {
    case "pac":
      return both(
        "En un EIA, la participación ciudadana dura 60 días desde la publicación del extracto (Ley 19.300, art. 29).",
        "En una DIA, dura 20 días y solo si el SEA la ordena a pedido de al menos 2 organizaciones o 10 personas directamente afectadas (Ley 19.300, art. 30 bis)."
      );
    case "pac_new_round":
      return both(
        "Si la Adenda cambia el proyecto de forma sustantiva, en un EIA se abre una nueva ronda de 30 días (Ley 19.300, art. 29; RSEIA art. 92).",
        "Si la Adenda cambia el proyecto de forma sustantiva, en una DIA se abre una nueva ronda de 10 días (Ley 19.300, art. 30 bis; RSEIA art. 96)."
      );
    default:
      return [];
  }
}

/** Said after every duration note, so the law's figure is never read as this window's length. */
export const RULE_NOT_WINDOW = "Es la regla de la ley; las fechas de esta etapa son las de arriba.";

/** What happens to an observation once sent. */
export function afterNotes(instrument?: Instrument): string[] {
  const claim =
    instrument === "EIA"
      ? "se resuelve en 60 días (Ley 19.300, art. 29)"
      : instrument === "DIA"
        ? "se resuelve en 30 días (Ley 19.300, art. 30 bis)"
        : "se resuelve en 60 días en un EIA (Ley 19.300, art. 29) y en 30 días en una DIA (art. 30 bis)";
  return [
    "El SEA debe responder cada observación admitida en la resolución que califica el proyecto (RCA) y publicar esa respuesta en su sitio al menos 5 días antes de decidir (Ley 19.300, arts. 29 y 30 bis).",
    `Si crees que no consideró tu observación, puedes presentar una reclamación (Ley 19.300, art. 20); ${claim}.`,
  ];
}

/** The platform does not deliver observations to e-SEIA: every receipt says so. */
export const NOT_A_FILING =
  "En esta demostración tu observación queda en la plataforma: no es una presentación ante el SEA. Para que sea oficial, preséntala también en e-SEIA.";
