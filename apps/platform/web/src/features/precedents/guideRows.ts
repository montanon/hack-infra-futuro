// The pure rules behind the evaluador's guide (HIF-246): each chapter as the agent judged it in
// the recorded run, ordered by what it left open. Nothing here reads the titular's answers.
import type { Chapter, Finding, PrecedentsFixture } from "./types";

/** One chapter as the agent sees it: its findings and their counts, from the fixture only. */
export interface ChapterAgentRow {
  chapter: Chapter;
  findings: Finding[];
  noEncontrado: number;
  parcial: number;
  /** Precedent frequency: the summed weight of the chapter's findings. */
  weight: number;
}

/** Items the agent left open in a chapter: not found plus partial. */
export const openItems = (row: ChapterAgentRow) => row.noEncontrado + row.parcial;

/**
 * Every chapter with the agent's counts, ordered by what the agent left open: most not-found
 * first, then heavier precedent weight, then chapter number. Takes no dispositions on purpose.
 */
export function chapterAgentRows(fixture: PrecedentsFixture): ChapterAgentRow[] {
  const rows = fixture.chapters.map((chapter) => {
    const findings = fixture.findings.filter((f) => f.theme === chapter.id);
    return {
      chapter,
      findings,
      noEncontrado: findings.filter((f) => f.status === "no_encontrado").length,
      parcial: findings.filter((f) => f.status === "parcial").length,
      weight: findings.reduce((sum, f) => sum + f.weight, 0),
    };
  });
  return rows.sort(
    (a, b) =>
      b.noEncontrado - a.noEncontrado || b.weight - a.weight || a.chapter.number - b.chapter.number
  );
}

/** "1 no encontrada" / "4 no encontradas". */
export function plural(n: number, one: string, many: string): string {
  return `${String(n)} ${n === 1 ? one : many}`;
}
