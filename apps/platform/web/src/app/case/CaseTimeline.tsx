import { ActivityTimeline, Badge, type ActivityGroup } from "@hif/web/ui";
import type { ReactNode } from "react";

import { shortDay } from "./caseFacts";
import { STAGES, rowDate, stageOf, type HistoryRow, type StageId } from "./seiaStages";

interface CaseTimelineProps {
  history: readonly HistoryRow[];
  /** What a step means, in the role's words: each role passes its own labels. */
  describe: (row: HistoryRow) => ReactNode;
  /** Who took the step, in the role's words; leave out to show no actor. */
  actorLabel?: (actor: string) => string;
  /** Steps shown per stage before "Ver los N pasos". */
  collapseAfter?: number;
}

/** The stage a row belongs to: where it took the case, or where it stood. */
const rowStage = (row: HistoryRow): StageId =>
  (row.to_state === null ? null : stageOf(row.to_state)) ?? stageOf(row.from_state) ?? "ingreso";

/** What happened to the case, grouped by SEIA stage, newest first, each step with its source. */
export function CaseTimeline({
  history,
  describe,
  actorLabel,
  collapseAfter = 10,
}: CaseTimelineProps) {
  const newest = [...history].sort((a, b) => b.seq - a.seq);
  const groups: ActivityGroup[] = [...STAGES].reverse().map((stage) => ({
    title: stage.label,
    items: newest
      .filter((row) => rowStage(row) === stage.id)
      .map((row) => {
        const start = row.kind === "assumption";
        return {
          id: String(row.seq),
          title: start ? "Punto de partida de la simulación" : describe(row),
          date: shortDay(rowDate(row)),
          dateTime: rowDate(row),
          meta: start || row.actor === null ? undefined : actorLabel?.(row.actor),
          aside: start || row.legal_source === null ? undefined : <Badge>{row.legal_source}</Badge>,
        };
      }),
  }));
  return (
    <ActivityTimeline
      label="Historia del caso"
      groups={groups}
      collapseAfter={collapseAfter}
      empty="El caso aún no tiene pasos registrados"
    />
  );
}
