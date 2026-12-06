import { useCallback, useEffect, useState } from "react";

const PARAM = "caso";

function caseFromAddress(): number | null {
  const raw = new URLSearchParams(window.location.search).get(PARAM);
  const id = raw === null ? NaN : Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

/** The open case, kept in the address (`?screen=titular&caso=<id>`) so a reload keeps it. */
export function useCaseInAddress() {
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
