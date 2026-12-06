import type { Outcome } from "@/map/outcomes";

/** Human label for how much of a similar's expediente was mined; never the raw value. */
export function coverageLabel(coverage: string): string {
  if (coverage === "indice_descargado") return "Índice descargado";
  return coverage === "sin_expediente" ? "Sin expediente minado" : "Con expediente minado";
}

/** Maps the SEIA `estado` text to the map legend's outcome bucket. */
export function estadoOutcome(estado: string | null | undefined): Outcome {
  const text = (estado ?? "").trim().toLowerCase();
  if (text === "aprobado") return "aprobado";
  if (text === "en calificación" || text === "en calificacion") return "en_calificacion";
  if (text === "no aprobado") return "no_aprobado";
  return "unknown";
}

/** "titular · tipología · año" for a similar's muted line; null when it has none of them. */
export function inventoryLine(similar: {
  titular?: string | null;
  typology_name?: string | null;
  presented_year?: number | null;
}): string | null {
  const parts = [
    similar.titular,
    similar.typology_name,
    typeof similar.presented_year === "number" ? String(similar.presented_year) : null,
  ].filter((part): part is string => typeof part === "string" && part !== "");
  return parts.length > 0 ? parts.join(" · ") : null;
}

/** The coverage section's closing line. */
export function minedLine(similars: { expediente_coverage: string }[]): string {
  const mined = similars.filter((s) => s.expediente_coverage === "full").length;
  return `${String(mined)} de ${String(similars.length)} similares tienen expediente minado`;
}
