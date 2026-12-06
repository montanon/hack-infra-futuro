/** Categories that color the expediente timeline's documents (HIF-234). */
export type TimelineCategory =
  "observaciones" | "conforme" | "titular" | "hito" | "participacion" | "otro";

export const CATEGORY_ORDER: readonly TimelineCategory[] = [
  "observaciones",
  "conforme",
  "titular",
  "hito",
  "participacion",
  "otro",
];

export const CATEGORY_LABEL: Record<TimelineCategory, string> = {
  observaciones: "Observaciones o rechazo",
  conforme: "Conforme",
  titular: "Presentación del titular",
  hito: "Hito del SEA",
  participacion: "Participación ciudadana",
  otro: "Otro",
};

export const normalize = (text: string) =>
  text
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "");

const RULES: readonly (readonly [TimelineCategory, RegExp])[] = [
  ["otro", /no participacion/],
  [
    "observaciones",
    /con observaciones|icsara|solicitud de aclaraciones|inadmisib|rechaz|desfavorable|termino anticipado|no admite|caducidad/,
  ],
  ["conforme", /conforme|favorable|aprueba|sin observaciones/],
  [
    "participacion",
    /participacion ciudadana|observacion ciudadana|observaciones ciudadanas|\bpac\b/,
  ],
  ["titular", /estudio de impacto|declaracion de impacto|adenda|carta del titular|presentacion/],
  [
    "hito",
    /resolucion|informe consolidado de la evaluacion|\(ice\)|admisib|ampliacion de plazo|suspension|calificacion/,
  ],
];

/** First matching rule wins; order matters (a rejecting RCA is "observaciones", not "hito"). */
export function categorize(kind: string): TimelineCategory {
  const text = normalize(kind);
  for (const [category, pattern] of RULES) {
    if (pattern.test(text)) return category;
  }
  return "otro";
}
