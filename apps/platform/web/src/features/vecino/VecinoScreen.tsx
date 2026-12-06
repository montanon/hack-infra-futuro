import { useCallback, useEffect, useState, type ReactNode } from "react";

import { CasePage } from "./CasePage";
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
  /** What the app offers on an open case, e.g. following it (features don't import each other). */
  caseActions?: (caseId: number) => ReactNode;
}

/** The neighbour's screen: the home, or one case when the address names it. */
export function VecinoScreen({ caseActions }: Props = {}) {
  const { caseId, open } = useCaseInAddress();
  return caseId === null ? (
    <Home onOpen={open} />
  ) : (
    <CasePage
      key={caseId}
      caseId={caseId}
      actions={caseActions?.(caseId)}
      onBack={() => {
        open(null);
      }}
    />
  );
}
