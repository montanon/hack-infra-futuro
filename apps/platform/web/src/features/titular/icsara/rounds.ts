// What the workspace shows, worked out from the case and its ICSARAs. Pure, so the rules are easy
// to read and test. A simulation lists every real ICSARA of its project whatever its state
// (services/icsara.for_case), so the round comes from the case's own steps, never from the data.
import type { Case, Icsara } from "../data";
import { isAnswered, type Answers } from "../draft";

export type Observation = Icsara["observations"][number];

export const PAGE_SIZE = 25;

const stepsOf = (current: Case, event: "issue_icsara" | "file_adenda") =>
  current.history.filter((s) => s.kind === "step" && s.event === event).length;

/** How many ICSARAs the SEA has issued in this case: 0 means none yet. */
export const issuedRounds = (current: Case) => stepsOf(current, "issue_icsara");

/** Whether the titular already filed the Adenda answering the latest ICSARA. */
export const latestRoundFiled = (current: Case) =>
  stepsOf(current, "file_adenda") >= issuedRounds(current);

/**
 * The ICSARA to answer for round `round`: that one when its observations are loaded, else the
 * newest earlier one that has them (the Kimal simulation's round 2 has none loaded yet).
 */
export function pickRound(list: Icsara[], round: number): Icsara | undefined {
  const issued = list.filter((i) => i.sequence <= round).sort((a, b) => b.sequence - a.sequence);
  return issued.find((i) => i.observations.length > 0) ?? issued[0];
}

export interface Chapter {
  no: string;
  label: string;
  ids: number[];
}

/** The chapters in the order the ICSARA prints them, each with its observations' ids. */
export function chaptersOf(observations: Observation[]): Chapter[] {
  const byNo = new Map<string, Chapter>();
  for (const o of observations) {
    let chapter = byNo.get(o.chapter_no);
    if (chapter === undefined) {
      const title = o.chapter_title === null ? "" : ` · ${o.chapter_title}`;
      chapter = { no: o.chapter_no, label: `Capítulo ${o.chapter_no}${title}`, ids: [] };
      byNo.set(o.chapter_no, chapter);
    }
    chapter.ids.push(o.id);
  }
  return [...byNo.values()];
}

export type Filter = "pending" | "answered" | "all";

/** Lower case, no accents: "Observación" matches "observacion". */
const fold = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

export interface View {
  chapter: string | null;
  filter: Filter;
  query: string;
}

/** The observations the view selects; `answers` decides the filter. */
export function select(observations: Observation[], view: View, answers: Answers): Observation[] {
  const words = fold(view.query).split(/\s+/).filter(Boolean);
  return observations.filter((o) => {
    if (view.chapter !== null && o.chapter_no !== view.chapter) return false;
    if (view.filter !== "all" && isAnswered(answers, o.id) !== (view.filter === "answered"))
      return false;
    if (words.length === 0) return true;
    const haystack = fold(
      `observacion ${o.number} capitulo ${o.chapter_no} ${o.chapter_title ?? ""} ${o.text ?? ""}`
    );
    return words.every((w) => haystack.includes(w));
  });
}
