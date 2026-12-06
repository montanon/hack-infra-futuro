// The seven stages a SEIA case goes through, as every role's case page shows them. Every kernel state
// has a stage: a new state fails the typecheck here until it gets one.
import type { StepStatus } from "@hif/web/ui";

import type { Case } from "@/api/client";

export type CaseState = Case["state"];
export type HistoryRow = Case["history"][number];

export type StageId =
  "ingreso" | "admision" | "evaluacion" | "icsara" | "ice" | "calificacion" | "despues";

export const STAGES: readonly { id: StageId; label: string }[] = [
  { id: "ingreso", label: "Ingreso" },
  { id: "admision", label: "Admisión" },
  { id: "evaluacion", label: "Evaluación" },
  { id: "icsara", label: "ICSARA y Adenda" },
  { id: "ice", label: "Informe final (ICE)" },
  { id: "calificacion", label: "Calificación (RCA)" },
  { id: "despues", label: "Después de la RCA" },
];

export const STAGE_OF: Record<CaseState, StageId> = {
  idea: "ingreso",
  pertinencia_requested: "ingreso",
  not_required: "ingreso",
  outside_seia: "ingreso",
  to_be_filed: "ingreso",
  filed: "admision",
  inadmissible: "admision",
  admitted: "evaluacion",
  early_terminated: "evaluacion",
  reposicion_pending: "evaluacion",
  // Where these two ended is read from the history; this is only the fallback.
  returned: "evaluacion",
  withdrawn: "evaluacion",
  awaiting_adenda: "icsara",
  adenda_review: "icsara",
  new_participation_round: "icsara",
  ice_issued: "ice",
  awaiting_permit: "ice",
  delay_denounced: "ice",
  rca_favourable: "calificacion",
  rca_unfavourable: "calificacion",
  deemed_approved: "calificacion",
  reversed_to_favourable: "calificacion",
  reversed_to_unfavourable: "calificacion",
  rca_firm_favourable: "calificacion",
  rca_firm_unfavourable: "calificacion",
  reclamacion_on_favourable: "despues",
  reclamacion_on_unfavourable: "despues",
  decided_on_favourable: "despues",
  decided_on_unfavourable: "despues",
  tribunal_on_favourable: "despues",
  tribunal_on_unfavourable: "despues",
  sentenced_on_favourable: "despues",
  sentenced_on_unfavourable: "despues",
  annulled_on_favourable: "despues",
  annulled_on_unfavourable: "despues",
  cassation_on_favourable: "despues",
  cassation_on_unfavourable: "despues",
  cassation_on_annulment_favourable: "despues",
  cassation_on_annulment_unfavourable: "despues",
  executing: "despues",
  lapse_verified: "despues",
  rca_lapsed: "despues",
  revision_underway: "despues",
  provisionally_suspended: "despues",
  sanction_procedure: "despues",
  programme_filed: "despues",
  programme_running: "despues",
  sanction_imposed: "despues",
  sanction_challenged: "despues",
  closure_in_consulta: "despues",
  revocation_in_consulta: "despues",
  rca_revoked: "despues",
};

/** The states where a case leaves the procedure for good, and how to say so. */
export const ENDED_HERE: Partial<Record<CaseState, string>> = {
  not_required: "No necesita evaluación ambiental",
  outside_seia: "Quedó fuera del SEIA",
  inadmissible: "No fue acogido a trámite",
  early_terminated: "La evaluación terminó antes de tiempo",
  returned: "Devuelto al titular",
  withdrawn: "El titular desistió",
  rca_firm_unfavourable: "El rechazo quedó firme",
  rca_lapsed: "La aprobación caducó",
  rca_revoked: "La aprobación fue revocada",
};

export const isCaseState = (state: string): state is CaseState => Object.hasOwn(STAGE_OF, state);

/** The stage of a state the API sends as text (a history row); null for an unknown name. */
export const stageOf = (state: string): StageId | null =>
  isCaseState(state) ? STAGE_OF[state] : null;

/** "Terminó aquí: El titular desistió" for an off-ramp state; null for any other. */
export function endedLabel(state: CaseState): string | null {
  const why = ENDED_HERE[state];
  return why === undefined ? null : `Terminó aquí: ${why}`;
}

/** When a step happened: its legal time when a record gives it, else when it was recorded. */
export const rowDate = (row: HistoryRow): string => row.occurred_at ?? row.recorded_at;

export interface StageView {
  id: StageId;
  label: string;
  status: StepStatus;
  /** When the case entered the stage (ISO), for the stages its history shows. */
  date: string | null;
  /** "Terminó aquí: …" on the stage where an off-ramp stopped the case. */
  ended: string | null;
}

/** Where an off-ramp stopped the case: the stage it left from, by the step that took it out. */
function stopStage(state: CaseState, history: readonly HistoryRow[]): StageId {
  const exit = [...history].reverse().find((r) => r.kind === "step" && r.to_state === state);
  return (exit && stageOf(exit.from_state)) ?? STAGE_OF[state];
}

/** The seven stages of a case at `state`, each with its status and entry date. */
export function caseStages(state: CaseState, history: readonly HistoryRow[]): StageView[] {
  const ended = endedLabel(state);
  const here = ended === null ? STAGE_OF[state] : stopStage(state, history);
  const at = STAGES.findIndex((s) => s.id === here);
  const entered = new Map<StageId, string>();
  const rows = [...history].sort((a, b) => a.seq - b.seq);
  const first = rows[0];
  const start = first && stageOf(first.from_state);
  if (first && start) entered.set(start, rowDate(first));
  for (const r of rows) {
    // An off-ramp keeps the case on the stage it left from: its step dates no stage of its own.
    if (r.to_state === null || !isCaseState(r.to_state) || r.to_state in ENDED_HERE) continue;
    const to = STAGE_OF[r.to_state];
    if (!entered.has(to)) entered.set(to, rowDate(r));
  }
  return STAGES.map((stage, i) => {
    const status: StepStatus =
      i < at ? "done" : i > at ? "upcoming" : ended === null ? "current" : "stopped";
    const date = i <= at ? (entered.get(stage.id) ?? null) : null;
    return { ...stage, status, date, ended: i === at ? ended : null };
  });
}
