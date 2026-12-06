import { useCallback, useEffect, useState, type ReactNode } from "react";

import { CasePage, type CaseFrameSlot, type TimelineSlot } from "./CasePage";
import { Home } from "./Home";

const PARAM = "caso";

function caseFromAddress(): number | null {
  const raw = new URLSearchParams(window.location.search).get(PARAM);
  const id = raw === null ? NaN : Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

/**
 * The case on show, kept in the address (`?screen=vecino&caso=<id>`), so a shared link opens it
 * and Back returns to the home.
 */
function useCaseInAddress() {
  const [caseId, setCaseId] = useState(caseFromAddress);
  useEffect(() => {
    const onPop = () => {
      setCaseId(caseFromAddress());
    };
    window.addEventListener("popstate", onPop);
    return () => {
      window.removeEventListener("popstate", onPop);
    };
  }, []);
  const open = useCallback((id: number | null) => {
    const address = new URL(window.location.href);
    if (id === null) address.searchParams.delete(PARAM);
    else address.searchParams.set(PARAM, String(id));
    window.history.pushState(null, "", address);
    setCaseId(id);
  }, []);
  return { caseId, open };
}

interface Props {
  /** The app's workspace of projects for the home; rows open a case with `open`. */
  workspace?: (open: (caseId: number) => void) => ReactNode;
  /** The app's shared case frame (header, ribbon, rail, follow); the feature fills its tabs. */
  frame?: CaseFrameSlot;
  /** The app's shared timeline for the Historia tab. */
  timeline?: TimelineSlot;
}

/** The neighbour's screen: the home, or one case when the address names it. */
export function VecinoScreen({ workspace, frame, timeline }: Props = {}) {
  const { caseId, open } = useCaseInAddress();
  return caseId === null ? (
    <Home onOpen={open} workspace={workspace?.(open)} />
  ) : (
    <CasePage
      key={caseId}
      caseId={caseId}
      frame={frame}
      timeline={timeline}
      onBack={() => {
        open(null);
      }}
    />
  );
}
