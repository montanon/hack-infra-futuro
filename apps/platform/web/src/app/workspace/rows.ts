// The workspace's rows, pure: what each cell says, which rows the chips keep, and their order.
import type { Case, CaseSummary } from "@/api/client";

/** The move a row offers its role: "Te toca: {label}". */
export interface NextMove {
  label: string;
}

/** A role's rule for "Te toca": the case (with the role's enabled moves) in, a move or null out. */
export type NextMoveFn = (detail: Case) => NextMove | null;

/** One row: the summary, and what is known so far of its detail and follow state. */
export interface WorkspaceRow {
  summary: CaseSummary;
  /** The case with the role's moves; undefined while loading or past the cap of 20. */
  detail: Case | undefined;
  /** undefined while unknown. */
  following: boolean | undefined;
  /** null: nothing waits on this role; undefined: not known. */
  move: NextMove | null | undefined;
}

export type SortKey = "plazo" | "paso" | "nombre";
export type ChipId = "tetoca" | "seguidos" | "todos";

/** At most this many cases are asked for their moves (critique 4). */
export const DETAIL_CAP = 20;

type Event = Case["enabled"][number]["event"];

/**
 * The ordinary procedure's moves, in the imperative, for the default "Te toca". Anything else
 * (desistir, recursos, invalidación) never makes a case wait on the role. Roles pass their own.
 */
const ORDINARY: Partial<Record<Event, string>> = {
  file_dia: "Presentar la DIA",
  file_eia: "Presentar el EIA",
  admit: "Acoger a trámite",
  publish_extract: "Publicar el extracto",
  open_pac: "Abrir la participación ciudadana",
  close_pac: "Cerrar la participación ciudadana",
  issue_icsara: "Emitir el ICSARA",
  file_adenda: "Presentar la Adenda",
  issue_ice: "Emitir el ICE",
  qualify_favourably: "Calificar favorablemente",
  qualify_with_conditions: "Calificar con condiciones",
  qualify_unfavourably: "Calificar desfavorablemente",
};

/** The first enabled move of the ordinary procedure with nothing missing. */
export const defaultNextMove: NextMoveFn = (detail) => {
  for (const move of detail.enabled) {
    const label = ORDINARY[move.event];
    if (label !== undefined && move.missing_guards.length === 0) return { label };
  }
  return null;
};

export function modeLabel(summary: CaseSummary): string | null {
  if (summary.mode === "replay") return "EXPEDIENTE REAL";
  if (summary.mode === "simulation") return "SIMULACIÓN";
  return null;
}

export function instrumentOf(detail: Case | undefined): "DIA" | "EIA" | null {
  if (detail === undefined) return null;
  if (detail.facts.includes("is_eia")) return "EIA";
  for (const row of detail.history) {
    if (row.event === "file_eia") return "EIA";
    if (row.event === "file_dia") return "DIA";
  }
  return null;
}

const MONTHS = [
  "ene",
  "feb",
  "mar",
  "abr",
  "may",
  "jun",
  "jul",
  "ago",
  "sept",
  "oct",
  "nov",
  "dic",
];

/** "6 dic": a calendar date (YYYY-MM-DD) or an instant, read in Chile. */
function shortDate(value: string): string {
  const day = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? value
    : new Intl.DateTimeFormat("en-CA", { timeZone: "America/Santiago" }).format(new Date(value));
  const [, month = "1", date = "1"] = day.split("-");
  return `${String(Number(date))} ${MONTHS[Number(month) - 1] ?? ""}`;
}

const FORKED = /desde el paso (\d+)/;

/** "#41 · desde el paso 142" for a fork, "#38 · iniciada el 6 dic" for a seeded simulation. */
export function originLine(summary: CaseSummary, detail: Case | undefined): string {
  const id = `#${String(summary.id)}`;
  const first = detail?.history[0];
  if (summary.mode !== "simulation" || first === undefined) return id;
  const forked = first.kind === "assumption" ? FORKED.exec(first.legal_source ?? "") : null;
  if (forked) return `${id} · desde el paso ${forked[1] ?? ""}`;
  return `${id} · iniciada el ${shortDate(first.recorded_at)}`;
}

/** "Participación cierra el 12 dic · 4 días hábiles", or null with no open window. */
export function deadlineText(summary: CaseSummary): string | null {
  const deadline = summary.next_deadline ?? null;
  if (deadline === null) return null;
  const left = summary.business_days_left ?? null;
  const days =
    left === null
      ? ""
      : left === 0
        ? " · hoy"
        : ` · ${String(left)} ${left === 1 ? "día hábil" : "días hábiles"}`;
  return `Participación cierra el ${shortDate(deadline)}${days}`;
}

/** Each project's newest simulation stays; the older ones fold away. Real cases always stay. */
export function collapse(rows: readonly CaseSummary[]): {
  main: CaseSummary[];
  older: CaseSummary[];
} {
  const newest = new Map<number, number>();
  for (const row of rows) {
    if (row.mode !== "simulation") continue;
    newest.set(row.project.id, Math.max(newest.get(row.project.id) ?? 0, row.id));
  }
  const isOlder = (row: CaseSummary) =>
    row.mode === "simulation" && newest.get(row.project.id) !== row.id;
  return { main: rows.filter((r) => !isOlder(r)), older: rows.filter(isOlder) };
}

/** The cases asked for their moves: the first 20 shown, in the API's order (newest step first). */
export function detailTargets(main: readonly CaseSummary[]): number[] {
  return main.slice(0, DETAIL_CAP).map((r) => r.id);
}

const fold = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

export function matches(summary: CaseSummary, query: string): boolean {
  const q = fold(query.trim());
  if (q === "") return true;
  return (
    fold(summary.project.name).includes(q) ||
    (summary.seia_id !== null && String(summary.seia_id).includes(q))
  );
}

export function sortRows<T extends CaseSummary>(rows: readonly T[], key: SortKey): T[] {
  const list = [...rows];
  if (key === "nombre") {
    return list.sort((a, b) => a.project.name.localeCompare(b.project.name, "es"));
  }
  if (key === "paso") return list.sort((a, b) => b.last_step_at.localeCompare(a.last_step_at));
  return list.sort((a, b) => {
    const x = a.next_deadline ?? null;
    const y = b.next_deadline ?? null;
    if (x === y) return b.last_step_at.localeCompare(a.last_step_at);
    if (x === null) return 1;
    if (y === null) return -1;
    return x.localeCompare(y);
  });
}

/** What is known of a row: details and follows fetched so far, and stars clicked meanwhile. */
export interface Known {
  details: ReadonlyMap<number, Case> | undefined;
  follows: ReadonlyMap<number, boolean> | undefined;
  starred: ReadonlyMap<number, boolean>;
  nextMove: NextMoveFn;
}

export function rowOf(summary: CaseSummary, known: Known): WorkspaceRow {
  const detail = known.details?.get(summary.id);
  // A real expediente is read-only (the API refuses its steps) and never notifies (critique 9):
  // nothing on it waits on anyone, and it cannot be followed.
  if (summary.mode === "replay") return { summary, detail, following: false, move: null };
  const following = known.starred.get(summary.id) ?? known.follows?.get(summary.id);
  const move = detail === undefined ? undefined : known.nextMove(detail);
  return { summary, detail, following, move };
}

/** Whether the chip keeps the row. */
export function keeps(chip: ChipId, row: WorkspaceRow): boolean {
  if (chip === "tetoca") return row.move !== null && row.move !== undefined;
  if (chip === "seguidos") return row.following === true;
  return true;
}
