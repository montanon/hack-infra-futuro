// Whether and which of the titular's answers to one ICSARA the evaluador sees (HIF-213).
import { useIcsaraAnswers, type Case, type Icsara, type IcsaraAnswer } from "./data";

/** What the evaluador can see of a round's answers. */
export type RoundAnswers =
  | { kind: "notFiled" }
  | { kind: "loading" }
  | { kind: "failed" }
  | { kind: "ready"; byObservation: ReadonlyMap<number, IcsaraAnswer> };

/**
 * Whether the history has a file_adenda step after the step that issued round `sequence` (the
 * n-th issue_icsara). False when that round was never issued in this case.
 */
export function adendaFiledFor(history: Case["history"], sequence: number): boolean {
  const steps = history.filter((s) => s.kind === "step");
  const issued = steps.filter((s) => s.event === "issue_icsara")[sequence - 1];
  if (issued === undefined) return false;
  return steps.some((s) => s.event === "file_adenda" && s.seq > issued.seq);
}

/** The round's answers, read only once its Adenda was filed. */
export function useRoundAnswers(
  caseId: number,
  round: Icsara,
  history: Case["history"]
): RoundAnswers {
  const filed = adendaFiledFor(history, round.sequence);
  const query = useIcsaraAnswers(caseId, round.id, filed);
  if (!filed) return { kind: "notFiled" };
  if (query.isError) return { kind: "failed" };
  if (query.data === undefined) return { kind: "loading" };
  return { kind: "ready", byObservation: new Map(query.data.map((a) => [a.observation_id, a])) };
}
