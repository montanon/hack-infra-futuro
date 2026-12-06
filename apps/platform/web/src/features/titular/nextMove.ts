// "Te toca" for the titular (critique 4): the first of their ordinary moves the kernel enables now.
import type { Case } from "./data";
import { eventLabel } from "./labels";

type Event = Case["enabled"][number]["event"];

/**
 * The titular's ordinary moves, most urgent first (titular.md 2.2). Withdrawing and the appeals are
 * always open to them, so they never make a case "wait" on the titular.
 */
const PRIMARY: readonly Event[] = [
  "file_adenda",
  "file_dia",
  "file_eia",
  "publish_extract",
  "publish_radio_notices",
  "report_execution_start",
];

/** "Te toca: Presentar la Adenda", or null when nothing ordinary waits on the titular. */
export function titularNextMove(detail: Case): { label: string } | null {
  const move = primaryMove(detail.enabled);
  return move === undefined ? null : { label: eventLabel(move.event) };
}

/** The primary move of a case, or undefined: the one "Ahora te toca" leads with. */
export function primaryMove(moves: Case["enabled"]): Case["enabled"][number] | undefined {
  for (const event of PRIMARY) {
    const move = moves.find((m) => m.event === event && m.missing_guards.length === 0);
    if (move !== undefined) return move;
  }
  return undefined;
}
