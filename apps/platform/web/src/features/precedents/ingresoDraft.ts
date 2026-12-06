// The pure pieces of "Nuevo ingreso" (HIF-246) kept out of IngresoForm.tsx: the draft the screen
// opens on (the subject's data and its DIA text), the datos labels, the live results' shape, and
// the map's copy (built from the fixture).
import type { ChapterReview, Datos, DatosKey, LiveReason } from "./fieldReviewLogic";
import type { Finding, PrecedentsFixture, ThemeId } from "./types";

export const DATOS_LABEL: Record<DatosKey, string> = {
  nombre: "Nombre del proyecto",
  instrumento: "Instrumento",
  tipologia: "Tipología",
  comuna: "Comuna",
};

export const INSTRUMENTS = [
  { value: "DIA", label: "DIA · Declaración de Impacto Ambiental" },
  { value: "EIA", label: "EIA · Estudio de Impacto Ambiental" },
];

export type LiveResult =
  | { text: string; findings: Finding[]; model: string | null; reason: LiveReason }
  | { text: string; error: string };

export const liveIds = (result: LiveResult | undefined): string[] =>
  result !== undefined && "findings" in result
    ? result.findings.map((f) => f.id).filter((id) => id.startsWith("live-"))
    : [];

export const needsLive = (review: ChapterReview) =>
  review.kind === "edited" || review.kind === "unrecorded";

export const draftDatos = ({ subject }: PrecedentsFixture): Datos => ({
  nombre: subject.name,
  instrumento: subject.instrument,
  tipologia: subject.tipologia ?? "",
  comuna: subject.comuna,
});

export const draftTexts = (fixture: PrecedentsFixture): Partial<Record<ThemeId, string>> =>
  Object.fromEntries(fixture.chapters.map((c) => [c.id, fixture.dia_excerpts?.[c.id] ?? ""]));

/** How long the search for comparables "runs" before the dots light up. */
export const SEARCH_MS = 1_200;

export const SEARCHING = "Buscando proyectos comparables cerca…";
export const OTHER_COMUNA = "Mapa disponible para la comuna del borrador de ejemplo";

const fold = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();

/** "Buscando proyectos comparables cerca: 1 con primer ICSARA (Data Center SCL02-SCL03, Colina)". */
export function comparablesCaption({ precedents }: PrecedentsFixture): string {
  const used = precedents.filter((p) => p.used);
  if (used.length === 0) return "Buscando proyectos comparables cerca: ninguno con primer ICSARA.";
  const names = used.map((p) => `${p.name}, ${p.comuna}`).join("; ");
  return `Buscando proyectos comparables cerca: ${String(used.length)} con primer ICSARA (${names})`;
}

/** The same comuna, whatever the case, accents or spaces the titular typed. */
export const sameComuna = (a: string, b: string) => fold(a) === fold(b);
