// The moments of a real expediente a simulation can start from, read from that case's own history.
import { shortDay } from "../case/caseFacts";
import type { HistoryRow } from "../case/seiaStages";

export interface SimulationPreset {
  key: "admitted" | "icsara" | "adenda";
  label: string;
  /** The seq of the step that reached it: the simulation replays the real steps up to here. */
  seq: number;
  /** The day that step happened in Chile ("2 abr 2023"), or null when the record has none. */
  day: string | null;
}

/** Each preset and the kernel event whose first step reaches it. */
const PRESETS: readonly { key: SimulationPreset["key"]; label: string; event: string }[] = [
  { key: "admitted", label: "Recién admitido", event: "admit" },
  { key: "icsara", label: "Con ICSARA emitido", event: "issue_icsara" },
  { key: "adenda", label: "Adenda presentada", event: "file_adenda" },
];

/**
 * The presets this history reached, in procedure order: each at the first step taken (never a
 * refused one) with its event. One the case never reached (a DIA with no ICSARA) is left out.
 */
export function simulationPresets(history: readonly HistoryRow[]): SimulationPreset[] {
  return PRESETS.flatMap(({ key, label, event }) => {
    const row = history.find((r) => r.kind === "step" && r.event === event);
    if (row === undefined) return [];
    return [
      {
        key,
        label,
        seq: row.seq,
        day: row.occurred_at === null ? null : shortDay(row.occurred_at),
      },
    ];
  });
}
