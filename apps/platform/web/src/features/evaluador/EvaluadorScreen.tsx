import { type ReactNode, useEffect, useState } from "react";

import { caseInAddress } from "./address";
import { CaseTabs, type TimelineParts } from "./CaseView";
import type { Case } from "./data";
import { OpenCaseForm } from "./OpenCaseForm";
import { useEvaluatorActor } from "./role";

/** What app/ composes into the screen (ADR-0021: a feature never imports app/). */
export interface EvaluadorSlots {
  /** The case list (app/workspace's CaseWorkspace); `actions` go in its header. */
  workspace: (parts: { onOpen: (caseId: number) => void; actions: ReactNode }) => ReactNode;
  /** The case page (app/case's LoadedCaseFrame) around the role's content. */
  caseFrame: (parts: {
    caseId: number;
    onBack: () => void;
    children: (caseData: Case) => ReactNode;
  }) => ReactNode;
  /** The history in the evaluador's words (app/case's CaseTimeline). */
  timeline: (parts: TimelineParts) => ReactNode;
  /** What app/ adds under the moves in "Ahora te toca" (on a real expediente: "Simular desde aquí"). */
  nowExtra?: (caseData: Case) => ReactNode;
}

/** The case on show, kept in the address (`?caso=`) so back, a reload or a link opens it again. */
function useOpenCase() {
  const [open, setOpen] = useState<number | null>(caseInAddress);
  useEffect(() => {
    const follow = () => {
      setOpen(caseInAddress());
    };
    window.addEventListener("popstate", follow);
    return () => {
      window.removeEventListener("popstate", follow);
    };
  }, []);
  const go = (caseId: number | null) => {
    const url = new URL(window.location.href);
    if (caseId === null) url.searchParams.delete("caso");
    else url.searchParams.set("caso", String(caseId));
    window.history.pushState(null, "", url);
    setOpen(caseId);
  };
  return [open, go] as const;
}

/**
 * The evaluador's desk: the cases, "Te toca" first, or any case by its number; an open case shows
 * what the kernel lets me decide now, the ICSARA observations, its history and its documents.
 */
export function EvaluadorScreen({ workspace, caseFrame, timeline, nowExtra }: EvaluadorSlots) {
  const actor = useEvaluatorActor();
  const [open, go] = useOpenCase();

  if (open === null) {
    return <>{workspace({ onOpen: go, actions: <OpenCaseForm onOpen={go} /> })}</>;
  }
  return (
    <div key={open}>
      {caseFrame({
        caseId: open,
        onBack: () => {
          go(null);
        },
        children: (caseData) => (
          <CaseTabs
            caseData={caseData}
            actor={actor}
            timeline={timeline}
            nowExtra={nowExtra?.(caseData)}
          />
        ),
      })}
    </div>
  );
}
