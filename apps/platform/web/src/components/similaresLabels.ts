import type { Outcome } from "@/map/outcomes";

/** Human label for how much of a similar's expediente was mined; never the raw value. */
export function coverageLabel(coverage: string): string {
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
