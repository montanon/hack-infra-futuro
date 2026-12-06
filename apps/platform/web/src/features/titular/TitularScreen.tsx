import type { ReactNode } from "react";

import { useCaseInAddress } from "./address";
import { CaseView, type FrameSlot, type HistorySlot } from "./CaseView";

interface Props {
  /** "Mis proyectos": the shared workspace with the titular's rule for "Te toca", from app/wiring. */
  home: ReactNode;
  /** The shared case page, from app/wiring. */
  frame: FrameSlot;
  history?: HistorySlot;
}

/** The project owner's screen: their projects, and one case to act on (HIF-142). */
export function TitularScreen({ home, frame, history }: Props) {
  const { caseId, open } = useCaseInAddress();
  if (caseId === null) return <>{home}</>;
  return (
    <CaseView
      key={caseId}
      caseId={caseId}
      frame={frame}
      history={history}
      onBack={() => {
        open(null);
      }}
    />
  );
}
