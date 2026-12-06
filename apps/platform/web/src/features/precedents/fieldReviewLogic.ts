// The pure rules behind "Nuevo ingreso" (HIF-246): the deterministic checks on the project's
// data, and how a chapter field maps to the recorded run. The recorded run read one text per
// chapter (fixture.dia_excerpts); its findings apply only while the field still holds that text.
import type { Disposition } from "./dispositions";
import type { CoverageStatus, Finding, PrecedentsFixture, ThemeId } from "./types";

export type DatosKey = "nombre" | "instrumento" | "tipologia" | "comuna";
export type Datos = Record<DatosKey, string>;

export const DATOS_KEYS: readonly DatosKey[] = ["nombre", "instrumento", "tipologia", "comuna"];

export const EMPTY_DATOS: Datos = { nombre: "", instrumento: "DIA", tipologia: "", comuna: "" };

/** One deterministic check on a project datum: fine, or what is wrong in plain words. */
export type DatosCheck = { ok: true } | { ok: false; message: string };

const TIPOLOGIA = /^[a-zñ]\.\d+$/i;

/** Collapse runs of whitespace and trim, so a reflowed paste still counts as the same text. */
export function normalise(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

export function checkDatum(key: DatosKey, value: string): DatosCheck {
  const v = value.trim();
  switch (key) {
    case "nombre":
      return v === "" ? { ok: false, message: "Falta el nombre del proyecto." } : { ok: true };
    case "comuna":
      return v === "" ? { ok: false, message: "Falta la comuna." } : { ok: true };
    case "tipologia":
      if (v === "") return { ok: false, message: "Falta la tipología." };
      return TIPOLOGIA.test(v)
        ? { ok: true }
        : {
            ok: false,
            message: "La tipología se escribe como letra, punto y número; por ejemplo, ñ.3.",
          };
    case "instrumento":
      return v === "DIA"
        ? { ok: true }
        : {
            ok: false,
            message: "Esta revisión asistida es para una DIA; un EIA sigue otro camino.",
          };
  }
}

/** What the recorded run says about one chapter field's text. */
export type ChapterReview =
  | { kind: "empty" }
  /** The run never read text for this chapter: nothing recorded to show. */
  | { kind: "unrecorded" }
  /** The text is not the one the run read: the recording no longer applies. */
  | { kind: "edited" }
  | { kind: "recorded"; findings: Finding[] }
  /** A live review of the titular's own text (only when the screen is given one). */
  | { kind: "live"; findings: Finding[]; model: string | null; reason: LiveReason }
  | { kind: "live_failed"; message: string };

/** Why a live review came back empty: the precedent has no rows for the chapter, or unknown. */
export type LiveReason = "sin_precedentes" | null;

export const LIVE_UNUSABLE = "El agente no devolvió observaciones utilizables; reintenta.";

/** A live result to show: an empty one is only a verdict when the precedent has no rows. */
export function liveChapterReview(
  findings: Finding[],
  model: string | null,
  reason: LiveReason
): ChapterReview {
  if (findings.length === 0 && reason !== "sin_precedentes") {
    return { kind: "live_failed", message: LIVE_UNUSABLE };
  }
  return { kind: "live", findings, model, reason };
}

/**
 * The not-found topics still unanswered among the findings each chapter shows for its current
 * text: recorded ones only while the text is the run's, live ones only for the text they read.
 */
export function pendingAnswers(
  reviews: readonly ChapterReview[],
  dispositions: Record<string, Disposition>
): number {
  return reviews
    .flatMap((r) => (r.kind === "recorded" || r.kind === "live" ? r.findings : []))
    .filter((f) => f.status === "no_encontrado" && dispositions[f.id] === undefined).length;
}

export function reviewChapter(
  fixture: PrecedentsFixture,
  theme: ThemeId,
  text: string
): ChapterReview {
  const said = normalise(text);
  if (said === "") return { kind: "empty" };
  const excerpt = fixture.dia_excerpts?.[theme];
  if (excerpt === undefined || normalise(excerpt) === "") return { kind: "unrecorded" };
  if (said !== normalise(excerpt)) return { kind: "edited" };
  return { kind: "recorded", findings: fixture.findings.filter((f) => f.theme === theme) };
}

/** The headline status of a recorded chapter, after the titular's answers. */
export type ChapterStatus = "no_encontrado" | "parcial" | "sin_observaciones" | "respondido";

/** Findings the titular should look at: everything the agent did not see covered. */
export const openable = (findings: Finding[]): Finding[] =>
  findings.filter((f) => f.status !== "cubierto");

export function chapterStatus(
  findings: Finding[],
  dispositions: Record<string, Disposition>
): ChapterStatus {
  const toAnswer = openable(findings);
  if (toAnswer.length === 0) return "sin_observaciones";
  const open = toAnswer.filter((f) => dispositions[f.id] === undefined);
  if (open.length === 0) return "respondido";
  return open.some((f) => f.status === "no_encontrado") ? "no_encontrado" : "parcial";
}

/** The used precedent's name, or a plain phrase when the fixture has none. */
export function usedPrecedentName(fixture: PrecedentsFixture): string {
  return fixture.precedents.find((p) => p.used)?.name ?? "expedientes comparables";
}

/** The spinner's lines for a chapter: real steps, with real counts from the fixture. */
export function chapterSteps(fixture: PrecedentsFixture, theme: ThemeId): string[] {
  const n = Math.max(0, ...fixture.findings.filter((f) => f.theme === theme).map((f) => f.weight));
  const precedent = usedPrecedentName(fixture);
  const compare =
    n > 0
      ? `Comparando con ${String(n)} ${n === 1 ? "solicitud" : "solicitudes"} del SEA a ${precedent}…`
      : `Comparando con lo que el SEA pidió a ${precedent}…`;
  return ["Leyendo el capítulo…", compare, "Buscando dónde lo respondes…"];
}

/** The chapter's line in the filed summary (submission.ts's ChapterSummary). */
export function chapterSummary(
  review: ChapterReview,
  dispositions: Record<string, Disposition>
): "ok" | "parcial" | "observado" | "respondido" | "editado" | "vacio" {
  switch (review.kind) {
    case "empty":
      return "vacio";
    case "unrecorded":
    case "edited":
    case "live_failed":
      return "editado";
    case "recorded":
    case "live": {
      const status = chapterStatus(review.findings, dispositions);
      if (status === "no_encontrado") return "observado";
      return status === "sin_observaciones" ? "ok" : status;
    }
  }
}

export const DATOS_STEPS = ["Revisando el dato…"];

/** Datos are quick; chapters take 1.2–2.0 s, varied by chapter so the cascade feels read. */
export const DATOS_REVIEW_MS = 600;

export function chapterReviewMs(chapterNumber: number): number {
  return 1200 + ((chapterNumber * 263) % 9) * 100;
}

const STATUS_WORDS: Record<CoverageStatus, [string, string]> = {
  no_encontrado: ["no encontrado", "no encontrados"],
  parcial: ["parcial", "parciales"],
  cubierto: ["cubierto", "cubiertos"],
};

/** "2 no encontrados · 1 parcial": the agent's own count for a chapter, in words. */
export function countLine(findings: Finding[]): string {
  if (findings.length === 0) return "Sin temas de los precedentes";
  return (Object.keys(STATUS_WORDS) as CoverageStatus[])
    .map((s) => ({ s, n: findings.filter((f) => f.status === s).length }))
    .filter(({ n }) => n > 0)
    .map(({ s, n }) => `${String(n)} ${STATUS_WORDS[s][n === 1 ? 0 : 1]}`)
    .join(" · ");
}

export interface GateInput {
  datos: Datos;
  /** The datos value each field was last reviewed with (absent: never reviewed). */
  reviewed: Readonly<Record<string, string>>;
  texts: Partial<Record<ThemeId, string>>;
  ready: boolean;
  pendingAnswers: number;
}

/** What still stands between the titular and "Presentar al SEA", in words; empty when nothing. */
export function missingForSubmit(fixture: PrecedentsFixture, input: GateInput): string[] {
  const missing: string[] = [];
  const datosOk = DATOS_KEYS.every(
    (k) => input.reviewed[k] === input.datos[k] && checkDatum(k, input.datos[k]).ok
  );
  if (!datosOk) missing.push("Completa y revisa los datos del proyecto.");
  const unreviewed = fixture.chapters.filter((c) => {
    const text = input.texts[c.id] ?? "";
    return normalise(text) !== "" && input.reviewed[c.id] !== text;
  }).length;
  if (unreviewed > 0) {
    missing.push(
      unreviewed === 1
        ? "Falta revisar 1 capítulo con texto."
        : `Faltan revisar ${String(unreviewed)} capítulos con texto.`
    );
  }
  if (!input.ready) {
    missing.push(
      `Responde ${String(input.pendingAnswers)} ${input.pendingAnswers === 1 ? "tema" : "temas"} que no encontramos («Lo corregí» o «No aplica»); también puedes hacerlo en Prueba ciega.`
    );
  }
  return missing;
}
