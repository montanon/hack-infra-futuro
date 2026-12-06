// What the case page says about a case and its project, in Spanish: pure, so the frame and its
// tests share it.
import type { Case, Project } from "@/api/client";
import type { ParticipationWindow } from "@/api/participation";

import type { HistoryRow } from "./seiaStages";

const SHORT = new Intl.DateTimeFormat("es-CL", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "America/Santiago",
});
const DAY_MONTH = new Intl.DateTimeFormat("es-CL", {
  day: "numeric",
  month: "short",
  timeZone: "America/Santiago",
});
const LONG = new Intl.DateTimeFormat("es-CL", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

/** A timestamp from the API as its day in Chile: "20 mar 2023". */
export const shortDay = (iso: string) => SHORT.format(new Date(iso));
/** A calendar day from the API (`2027-01-17`): "17 de enero de 2027". */
export const longDay = (iso: string) => LONG.format(new Date(`${iso}T00:00:00Z`));

export type CaseKind = "real" | "simulation";

/** "real" for a benchmark replayed step by step, "simulation" for a demo run; null otherwise. */
export function caseKind(mode: string): CaseKind | null {
  if (mode === "replay") return "real";
  if (mode === "simulation") return "simulation";
  return null;
}

export const KIND_BADGE: Record<CaseKind, string> = {
  real: "EXPEDIENTE REAL",
  simulation: "SIMULACIÓN",
};

// services/simulations.py FORK_REASON: "simulación desde el paso {seq} del expediente real #{id}".
const FORKED_AT = /simulación desde el paso (\d+)/;

/**
 * Tells simulations of one project apart: "#41 · desde el paso 142" for a fork of a real expediente,
 * "#38 · iniciada el 6 dic" for a seeded one. Null for any case that is not a simulation.
 */
export function simulationLabel(c: Pick<Case, "id" | "mode" | "history">): string | null {
  if (c.mode !== "simulation") return null;
  const id = `#${String(c.id)}`;
  const first = [...c.history].sort((a, b) => a.seq - b.seq)[0];
  if (first === undefined) return id;
  const forked = first.kind === "assumption" ? FORKED_AT.exec(first.legal_source ?? "") : null;
  if (forked !== null) return `${id} · desde el paso ${forked[1] ?? ""}`;
  return `${id} · iniciada el ${DAY_MONTH.format(new Date(first.recorded_at))}`;
}

const takesObservations = (kind: string) => kind === "pac" || kind === "pac_new_round";

/** The rail's deadline: when the open citizen participation closes, or when the next one opens. */
export function nextDeadline(all: readonly ParticipationWindow[]): string | null {
  const windows = all.filter((w) => takesObservations(w.kind));
  const open = windows.find((w) => w.status === "open");
  if (open !== undefined)
    return open.closes_on === null
      ? "Participación ciudadana abierta, sin fecha de cierre informada"
      : `Participación ciudadana cierra el ${longDay(open.closes_on)}`;
  const opensOn = windows.find((w) => w.status === "upcoming" && w.opens_on !== null)?.opens_on;
  return opensOn === undefined || opensOn === null
    ? null
    : `Participación ciudadana abre el ${longDay(opensOn)}`;
}

const PARTICLES = new Set(["de", "del", "la", "las", "los", "y"]);
const capital = (word: string) =>
  word.replace(
    /(^|[-'’])(\p{L})/gu,
    (_, sep: string, letter: string) => sep + letter.toUpperCase()
  );

/**
 * A region or comuna as the API names it ("METROPOLITANA DE SANTIAGO") in Spanish title case:
 * "Metropolitana de Santiago", "Libertador General Bernardo O'Higgins". Accents are kept.
 */
export function placeName(name: string): string {
  return name
    .trim()
    .toLocaleLowerCase("es-CL")
    .split(/\s+/)
    .map((word, i) => (i > 0 && PARTICLES.has(word) ? word : capital(word)))
    .join(" ");
}

/** "Antofagasta, Metropolitana de Santiago". */
export const placeNames = (places: readonly { name: string }[]) =>
  places.map((p) => placeName(p.name)).join(", ");

export interface ProjectFacts {
  instrument: "DIA" | "EIA" | null;
  titular: string | null;
  comunas: string;
  regions: string;
}

function instrumentOf(text: string | null | undefined): ProjectFacts["instrument"] {
  const upper = text?.toUpperCase() ?? "";
  if (upper.includes("EIA")) return "EIA";
  if (upper.includes("DIA")) return "DIA";
  return null;
}

/**
 * The project card's lines. The instrument comes from the case's filing step when its history has
 * one; otherwise, as the titular, from the case's expediente (by name), else the newest one.
 */
export function projectFacts(
  project: Project,
  history: readonly HistoryRow[],
  expedienteName: string | null
): ProjectFacts {
  const own =
    project.expedientes.find((e) => e.name === expedienteName) ?? project.expedientes[0] ?? null;
  const filing = history.find((r) => r.event === "file_dia" || r.event === "file_eia");
  return {
    instrument: instrumentOf(filing?.event?.slice("file_".length) ?? own?.instrument),
    titular: own?.titular_name ?? null,
    comunas: placeNames(project.comunas),
    regions: placeNames(project.regions),
  };
}
