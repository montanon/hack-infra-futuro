// The seven stages of the SEIA a case's state falls in, for the workspace's stage chip. Every
// kernel state is placed: a new one fails the typecheck here until it is.
// TODO(integrator): app/case/seiaStages.ts (task 6) holds the same mapping; once both are in, use
// that one and delete this file.
import type { CaseSummary } from "@/api/client";

export type CaseState = CaseSummary["state"];

type StageNumber = 1 | 2 | 3 | 4 | 5 | 6 | 7;

const STAGES: Record<StageNumber, string> = {
  1: "Ingreso",
  2: "Admisión",
  3: "Evaluación",
  4: "ICSARA y Adenda",
  5: "Informe final (ICE)",
  6: "Calificación (RCA)",
  7: "Después de la RCA",
};

/** A stage number, or why the case left the procedure (the off-ramps). */
const STAGE_OF: Record<CaseState, StageNumber | { ended: string }> = {
  idea: 1,
  pertinencia_requested: 1,
  to_be_filed: 1,
  not_required: { ended: "no necesita evaluación ambiental" },
  outside_seia: { ended: "quedó fuera del SEIA" },
  filed: 2,
  inadmissible: { ended: "no fue acogido a trámite" },
  admitted: 3,
  early_terminated: { ended: "evaluación terminada antes de tiempo" },
  reposicion_pending: 3,
  returned: { ended: "devuelto al titular" },
  withdrawn: { ended: "el titular desistió" },
  awaiting_adenda: 4,
  adenda_review: 4,
  new_participation_round: 4,
  ice_issued: 5,
  awaiting_permit: 5,
  delay_denounced: 5,
  rca_favourable: 6,
  rca_unfavourable: 6,
  deemed_approved: 6,
  reversed_to_favourable: 6,
  reversed_to_unfavourable: 6,
  rca_firm_favourable: 6,
  rca_firm_unfavourable: 6,
  reclamacion_on_favourable: 7,
  reclamacion_on_unfavourable: 7,
  decided_on_favourable: 7,
  decided_on_unfavourable: 7,
  tribunal_on_favourable: 7,
  tribunal_on_unfavourable: 7,
  sentenced_on_favourable: 7,
  sentenced_on_unfavourable: 7,
  annulled_on_favourable: 7,
  annulled_on_unfavourable: 7,
  cassation_on_favourable: 7,
  cassation_on_unfavourable: 7,
  cassation_on_annulment_favourable: 7,
  cassation_on_annulment_unfavourable: 7,
  executing: 7,
  lapse_verified: 7,
  rca_lapsed: 7,
  revision_underway: 7,
  provisionally_suspended: 7,
  sanction_procedure: 7,
  programme_filed: 7,
  programme_running: 7,
  sanction_imposed: 7,
  sanction_challenged: 7,
  closure_in_consulta: 7,
  revocation_in_consulta: 7,
  rca_revoked: 7,
};

export interface StageChip {
  /** 1 to 7; absent when the case left the procedure. */
  step?: StageNumber;
  label: string;
}

export function stageChip(state: CaseState): StageChip {
  const stage = STAGE_OF[state];
  if (typeof stage === "object") return { label: `Terminó: ${stage.ended}` };
  return { step: stage, label: STAGES[stage] };
}
