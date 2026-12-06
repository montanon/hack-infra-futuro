import { Stepper } from "@hif/web/ui";
import type { ReactNode } from "react";

import { shortDay } from "./caseFacts";
import { caseStages, type CaseState, type HistoryRow } from "./seiaStages";

interface ProcessRibbonProps {
  state: CaseState;
  history: readonly HistoryRow[];
  /** A line under the current stage: "Participación abierta hasta 17 ene". */
  note?: ReactNode;
}

/** The seven SEIA stages of one case: where it is (or stopped) and when it entered each. */
export function ProcessRibbon({ state, history, note }: ProcessRibbonProps) {
  const steps = caseStages(state, history).map((stage) => ({
    id: stage.id,
    label: stage.label,
    status: stage.status,
    date: stage.date === null ? undefined : shortDay(stage.date),
    sublabel: stage.ended ?? (stage.status === "current" ? note : undefined),
  }));
  return <Stepper label="Etapas del proceso" steps={steps} />;
}
