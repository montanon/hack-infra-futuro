// The pure pieces of "Nuevo ingreso" (HIF-246) kept out of IngresoForm.tsx: the draft the screen
// opens on (the subject's data and its DIA text), the datos labels, and the live results' shape.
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
