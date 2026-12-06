// "Simular desde aquí" composed for a role's case page: the picker, the role's API call, and the
// way to the new simulation.
import type { ReactNode } from "react";

import type { HistoryRow } from "../case/seiaStages";
import { SimulateFromHere, type StartSimulation } from "../replay";

/**
 * Shows the evaluador's new simulation: `?screen=evaluador&caso=<id>` pushed to the address (other
 * parameters dropped), then a popstate so the screen and the open case follow it.
 */
export function openSimulation(simulationId: number): void {
  const url = new URL(window.location.href);
  url.search = new URLSearchParams({ screen: "evaluador", caso: String(simulationId) }).toString();
  window.history.pushState(null, "", url);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/** The picker for this case: nothing unless it is a real expediente with a moment to start from. */
export function simulateFromHere(
  caseData: { id: number; mode: string; history: readonly HistoryRow[] },
  start: StartSimulation
): ReactNode {
  return <SimulateFromHere caseData={caseData} start={start} onOpened={openSimulation} />;
}
