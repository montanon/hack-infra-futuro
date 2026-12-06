// What the vecino's case page says about a case and its project: pure, so the tabs and the
// app's shared timeline (through index.ts) share it.
import {
  takesObservations,
  type Case,
  type CaseEvent,
  type ParticipationWindow,
  type Project,
} from "./data";
import type { Instrument } from "./legalNotes";
import { ACTOR, eventLabel, stageLabel } from "./words";

/** The map with every project, where a neighbour looks for the ones near them. */
export const MAP = "?screen=mapa";

export const INSTRUMENT: Record<Instrument, string> = {
  EIA: "Estudio de Impacto Ambiental (EIA)",
  DIA: "Declaración de Impacto Ambiental (DIA)",
};

export type Expediente = Project["expedientes"][number];

/** The case's own expediente (by name), else the project's first. */
export function expedienteOf(project: Project | undefined, name: string | null) {
  if (project === undefined) return null;
  return project.expedientes.find((e) => e.name === name) ?? project.expedientes[0] ?? null;
}

/** EIA or DIA: from the case's facts or filing step, else from its expediente. */
export function instrumentOf(c: Case, expediente: Expediente | null): Instrument | undefined {
  if (c.facts.includes("is_eia")) return "EIA";
  const filing = c.history.find((r) => r.event === "file_eia" || r.event === "file_dia");
  if (filing !== undefined) return filing.event === "file_eia" ? "EIA" : "DIA";
  const text = expediente?.instrument?.toUpperCase() ?? "";
  if (text.includes("EIA")) return "EIA";
  if (text.includes("DIA")) return "DIA";
  return undefined;
}

/** "US$ 1.480 millones" from the API's dollars; null when unknown. */
export function investmentText(usd: string | null): string | null {
  const n = usd === null ? NaN : Number(usd);
  if (!Number.isFinite(n) || n <= 0) return null;
  const grouped = (x: number) => Math.round(x).toLocaleString("es-CL");
  return n >= 1_000_000 ? `US$ ${grouped(n / 1_000_000)} millones` : `US$ ${grouped(n)}`;
}

/** "¿Qué es?" in lines; a fact the API does not have is left out. */
export function whatLines(c: Case, expediente: Expediente | null): string[] {
  const instrument = instrumentOf(c, expediente);
  const investment = investmentText(expediente?.investment_usd ?? null);
  const titular = expediente?.titular_name ?? null;
  return [
    instrument === undefined ? null : INSTRUMENT[instrument],
    expediente?.typology_name ?? null,
    titular === null ? null : `Titular: ${titular}`,
    investment === null ? null : `Inversión: ${investment}`,
  ].filter((line) => line !== null);
}

const count = (n: number, one: string, many: string) => `${String(n)} ${n === 1 ? one : many}`;

/** "5 regiones · 35 comunas", without the part the API does not have. */
export function whereLine(project: Project): string {
  return [
    project.regions.length > 0 ? count(project.regions.length, "región", "regiones") : null,
    project.comunas.length > 0 ? count(project.comunas.length, "comuna", "comunas") : null,
  ]
    .filter((part) => part !== null)
    .join(" · ");
}

/** What a neighbour can do about citizen participation now. */
export type ParticipationNow =
  | { kind: "open"; closesOn: string | null }
  | { kind: "upcoming"; opensOn: string }
  | { kind: "closed"; closesOn: string | null; bySea: boolean }
  | { kind: "none" };

export function participationNow(windows: readonly ParticipationWindow[]): ParticipationNow {
  const pac = windows.filter((w) => takesObservations(w.kind));
  const open = pac.find((w) => w.status === "open");
  if (open !== undefined) return { kind: "open", closesOn: open.closes_on };
  const opensOn = pac.find((w) => w.status === "upcoming" && w.opens_on !== null)?.opens_on;
  if (opensOn !== undefined && opensOn !== null) return { kind: "upcoming", opensOn };
  const closed = pac
    .filter((w) => w.status === "closed")
    .sort((a, b) => (b.closes_on ?? "").localeCompare(a.closes_on ?? ""))[0];
  if (closed !== undefined)
    return { kind: "closed", closesOn: closed.closes_on, bySea: closed.closed_by_sea };
  return { kind: "none" };
}

/** What a step means to a neighbour. */
export function describeStep(event: CaseEvent): string {
  switch (event.kind) {
    case "step":
      // By the event, not the target state: a step that stays in its state (closing a
      // participation round) would otherwise read as a repeat of the row before it.
      return (
        (event.event === null ? null : eventLabel(event.event)) ??
        (event.to_state === null ? "Avanzó de etapa" : stageLabel(event.to_state))
      );
    case "rejection":
      return "Se intentó un paso que la ley no permite en esta etapa";
    default:
      return `El registro empieza en: ${stageLabel(event.from_state)}`;
  }
}

/** Who took a step, for a neighbour. */
export const actorLabel = (actor: string) => ACTOR[actor] ?? "Otro actor";
