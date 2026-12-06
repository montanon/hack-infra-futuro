// What was observed or rejected in the similar projects, from their e-SEIA documents (HIF-243).
// Pure counters over structural types: lib/ imports no other level.
import { categorize, normalize } from "./timelineCategories";

export interface IndexDocument {
  date: string | null;
  kind: string;
  title: string;
  url: string | null;
}

export interface SimilarIndex {
  documents: IndexDocument[];
  fetch_status: "pending" | "running" | "done" | "failed" | "blocked" | null;
}

const ICSARA = /icsara|solicitud de aclaraciones/;
const RECHAZO = /rechaz|inadmisib|desfavorable|termino anticipado/;

export const isIcsara = (kind: string) => ICSARA.test(normalize(kind));
export const isRechazo = (kind: string) => RECHAZO.test(normalize(kind));

/** The documents that observe or reject the project, by date (undated last). */
export function observaciones(documents: readonly IndexDocument[]): IndexDocument[] {
  return documents
    .filter((d) => categorize(d.kind) === "observaciones")
    .sort((a, b) => (a.date ?? "9999").localeCompare(b.date ?? "9999"));
}

export interface ObservacionesSummary {
  conObservaciones: number;
  total: number;
  icsara: number;
  rechazos: number;
}

export function summarize(similars: readonly SimilarIndex[]): ObservacionesSummary {
  const all = similars.flatMap((s) => s.documents);
  return {
    conObservaciones: similars.filter((s) => observaciones(s.documents).length > 0).length,
    total: similars.length,
    icsara: all.filter((d) => isIcsara(d.kind)).length,
    rechazos: all.filter((d) => isRechazo(d.kind)).length,
  };
}

export function summaryLine(s: ObservacionesSummary): string {
  return `${String(s.conObservaciones)} de ${String(s.total)} similares con observaciones · ${String(s.icsara)} rondas ICSARA en total · ${String(s.rechazos)} rechazos o inadmisibilidades`;
}

export interface DownloadProgress {
  /** Similars whose index was ever requested. */
  requested: number;
  done: number;
  inFlight: number;
}

export function downloadProgress(similars: readonly SimilarIndex[]): DownloadProgress {
  const requested = similars.filter((s) => s.fetch_status !== null);
  return {
    requested: requested.length,
    done: requested.filter((s) => s.fetch_status === "done").length,
    inFlight: requested.filter((s) => s.fetch_status === "pending" || s.fetch_status === "running")
      .length,
  };
}

/** "Descargando documentos de los similares: N de M", or null when nothing is downloading. */
export function downloadingLine(similars: readonly SimilarIndex[]): string | null {
  const progress = downloadProgress(similars);
  if (progress.inFlight === 0) return null;
  return `Descargando documentos de los similares: ${String(progress.done)} de ${String(progress.requested)}`;
}

export const POLL_MS = 5000;
export const MAX_POLLS = 36;

/** Poll again only while a download is in flight and the limit (about 3 minutes) is not reached. */
export function shouldPoll(similars: readonly SimilarIndex[], polls: number): boolean {
  return polls < MAX_POLLS && downloadProgress(similars).inFlight > 0;
}

/** What a similar's section says when it has no observing document. */
export function emptyMessage(similar: SimilarIndex): string {
  if (similar.fetch_status === "pending" || similar.fetch_status === "running") {
    return "Descargando su índice desde el e-SEIA…";
  }
  if (similar.documents.length > 0) return "Sin observaciones en su índice";
  if (similar.fetch_status === "failed" || similar.fetch_status === "blocked") {
    return "No pudimos traer su índice (lo intentaremos de nuevo)";
  }
  return "Sin índice disponible";
}
