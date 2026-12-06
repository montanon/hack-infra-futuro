// The ficha's facts about a project and its evaluation, in Spanish: pure, so the header, the
// "¿En qué va?" block, the rail and their tests share them. A fact the API does not give is null,
// and the page leaves it out: nothing here is invented.
import type { Case, Project } from "@/api/client";

import { longDay, placeName, placeNames, projectFacts } from "./caseFacts";

export { placeName, placeNames };
import type { HistoryRow } from "./seiaStages";

export type Expediente = Project["expedientes"][number];

export const FOOTER =
  "Territoria muestra información pública del SEIA en lenguaje simple. Cada dato enlaza a su fuente. No reemplaza al Servicio de Evaluación Ambiental.";

/** Ley 19.300 in the BCN's Ley Chile (corpus seia/procedure.md, confidence: official). */
export const LEY_19300_URL = "https://www.bcn.cl/leychile/navegar?idNorma=30667";

/**
 * The project's expediente in the SEIA: the one e-SEIA lists (it has a seia_id). A simulation's own
 * expediente on the platform has no listing data, so the real one speaks for the project.
 */
export function seiaExpediente(project: Project, expedienteName: string | null): Expediente | null {
  const listed = project.expedientes.filter((e) => e.seia_id !== null);
  return (
    listed.find((e) => e.name === expedienteName) ??
    listed[0] ??
    project.expedientes.find((e) => e.name === expedienteName) ??
    project.expedientes[0] ??
    null
  );
}

const INSTRUMENT_NAME = {
  EIA: "Estudio de Impacto Ambiental (EIA)",
  DIA: "Declaración de Impacto Ambiental (DIA)",
} as const;

export type Instrument = keyof typeof INSTRUMENT_NAME;

export function instrumentOf(
  project: Project,
  history: readonly HistoryRow[],
  expedienteName: string | null
): Instrument | null {
  return projectFacts(project, history, expedienteName).instrument;
}

export const instrumentName = (instrument: Instrument) => INSTRUMENT_NAME[instrument];

/** "b.1) Líneas de transmisión eléctrica de alto voltaje" → "Líneas de transmisión …". */
export function typologyLabel(name: string | null): string | null {
  const plain = (name ?? "").replace(/^\s*[a-zñ](?:\.\d+)*\)\s*/i, "").trim();
  return plain === "" ? null : plain;
}

const count = (n: number, one: string, many: string) => `${String(n)} ${n === 1 ? one : many}`;

/** "5 regiones · 35 comunas"; null when the project names neither. */
export function placeLabel(project: Pick<Project, "regions" | "comunas">): string | null {
  const parts = [
    project.regions.length > 0 ? count(project.regions.length, "región", "regiones") : null,
    project.comunas.length > 0 ? count(project.comunas.length, "comuna", "comunas") : null,
  ].filter((p) => p !== null);
  return parts.length === 0 ? null : parts.join(" · ");
}

/** "US$ 1.480 millones" from the listing's dollars ("1480000000.0"); null when not stated. */
export function investmentLabel(usd: string | null): string | null {
  const dollars = Number(usd ?? "");
  if (usd === null || !Number.isFinite(dollars) || dollars <= 0) return null;
  const millions = dollars / 1_000_000;
  const format = new Intl.NumberFormat("es-CL", {
    maximumFractionDigits: millions < 10 ? 1 : 0,
    useGrouping: "always",
  });
  return `US$ ${format.format(millions)} millones`;
}

const DAY_MS = 86_400_000;
const dayOf = (iso: string) => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`);

/** Calendar days from one day (`2023-10-31`) to another, both as the API gives them. */
export const calendarDays = (from: string, to: string) =>
  Math.round((dayOf(to) - dayOf(from)) / DAY_MS);

export interface Evaluation {
  days: number;
  /** The day it was filed, in words. */
  from: string;
  /** The day it was qualified, in words; null while it is still being evaluated. */
  to: string | null;
}

const isRca = (state: string | null) =>
  state !== null && (state.startsWith("rca_") || state === "deemed_approved");
const isQualifying = (row: HistoryRow) =>
  row.kind === "step" && isRca(row.to_state) && !isRca(row.from_state);

/** The filing and qualification days: a real expediente's from its listing, a simulation's from its steps. */
function evaluationDays(
  caseData: Pick<Case, "mode" | "history">,
  expediente: Expediente | null
): { filed: string | null; qualified: string | null } {
  if (caseData.mode !== "simulation")
    return { filed: expediente?.filed_on ?? null, qualified: expediente?.qualified_on ?? null };
  const filing = caseData.history.find((r) => r.event === "file_eia" || r.event === "file_dia");
  const qualifying = caseData.history.find(isQualifying);
  return { filed: filing?.occurred_at ?? null, qualified: qualifying?.occurred_at ?? null };
}

/** Days in environmental evaluation: filing to qualification, or to today while it is open. */
export function evaluation(
  caseData: Pick<Case, "mode" | "history">,
  expediente: Expediente | null,
  today: Date
): Evaluation | null {
  const { filed, qualified } = evaluationDays(caseData, expediente);
  if (filed === null) return null;
  const end = qualified ?? today.toISOString().slice(0, 10);
  const days = calendarDays(filed, end);
  if (days < 0) return null;
  return {
    days,
    from: longDay(filed.slice(0, 10)),
    to: qualified === null ? null : longDay(qualified.slice(0, 10)),
  };
}

export interface LegalTerm {
  value: string;
  hint: string;
}

// Corpus seia/procedure.md (official): EIA 120 días hábiles, extended once by 60 (Ley 19.300
// arts. 15, 16); DIA 60 días hábiles, extended once by 30 (arts. 18, 19).
const LEGAL_TERM: Record<Instrument, LegalTerm> = {
  EIA: {
    value: "120 días hábiles",
    hint: "Ampliable una vez hasta 180 días hábiles (Ley 19.300, arts. 15 y 16)",
  },
  DIA: {
    value: "60 días hábiles",
    hint: "Ampliable una vez hasta 90 días hábiles (Ley 19.300, arts. 18 y 19)",
  },
};

export const legalTerm = (instrument: Instrument) => LEGAL_TERM[instrument];

/** How many times the SEA asked questions (ICSARA) in this case. */
export const icsaraRounds = (history: readonly HistoryRow[]) =>
  history.filter((r) => r.kind === "step" && r.event === "issue_icsara").length;

/** Everything the ficha says about a project, each null when the listing does not state it. */
export interface Ficha {
  expediente: Expediente | null;
  listingStatus: string | null;
  instrument: Instrument | null;
  typology: string | null;
  titular: string | null;
  investment: string | null;
  place: string | null;
  /** The expediente in e-SEIA: every "Ver fuente". */
  url: string | null;
}

function listingFacts(listed: Expediente | null) {
  if (listed === null)
    return { listingStatus: null, typology: null, titular: null, investment: null, url: null };
  return {
    listingStatus: listed.listing_status,
    typology: typologyLabel(listed.typology_name),
    titular: listed.titular_name,
    investment: investmentLabel(listed.investment_usd),
    url: listed.url,
  };
}

export function fichaOf(
  project: Project | null,
  history: readonly HistoryRow[],
  expedienteName: string | null
): Ficha {
  const listed = project === null ? null : seiaExpediente(project, expedienteName);
  return {
    expediente: listed,
    // A simulation's own expediente may not say its instrument; the listed one does.
    instrument:
      project === null
        ? null
        : (instrumentOf(project, history, expedienteName) ??
          instrumentOf(project, history, listed?.name ?? null)),
    place: project === null ? null : placeLabel(project),
    ...listingFacts(listed),
  };
}
