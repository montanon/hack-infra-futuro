// The kernel's names, in plain Spanish for a neighbour. Every state has a label: a new kernel state
// fails the typecheck here until it gets one.
import type { CaseState, WindowKind, WindowStatus } from "./data";

export type Phase = "antes" | "evaluacion" | "decidido" | "reclamos" | "fiscalizacion";

export const PHASE_LABEL: Record<Phase, string> = {
  antes: "Antes de la evaluación",
  evaluacion: "En evaluación",
  decidido: "Decidido",
  reclamos: "Reclamaciones",
  fiscalizacion: "Fiscalización",
};

export const STAGE: Record<CaseState, { label: string; phase: Phase }> = {
  idea: { label: "Idea, aún no presentada", phase: "antes" },
  pertinencia_requested: { label: "Se consultó si debe entrar al SEIA", phase: "antes" },
  not_required: { label: "No necesita evaluación ambiental", phase: "decidido" },
  outside_seia: { label: "Fuera del SEIA", phase: "decidido" },
  to_be_filed: { label: "Por presentar al SEIA", phase: "antes" },
  filed: { label: "Presentado, se revisa si se acoge a trámite", phase: "evaluacion" },
  inadmissible: { label: "No fue acogido a trámite", phase: "decidido" },
  admitted: { label: "En evaluación ambiental", phase: "evaluacion" },
  awaiting_adenda: { label: "Esperando las respuestas del titular", phase: "evaluacion" },
  adenda_review: { label: "Se revisan las respuestas del titular", phase: "evaluacion" },
  new_participation_round: { label: "Nueva ronda de participación ciudadana", phase: "evaluacion" },
  early_terminated: { label: "Evaluación terminada antes de tiempo", phase: "decidido" },
  reposicion_pending: { label: "Se reclamó el término anticipado", phase: "reclamos" },
  returned: { label: "Devuelto al titular", phase: "decidido" },
  withdrawn: { label: "El titular desistió", phase: "decidido" },
  ice_issued: { label: "Informe final de la evaluación emitido", phase: "evaluacion" },
  awaiting_permit: { label: "Esperando permisos sectoriales", phase: "evaluacion" },
  delay_denounced: { label: "Se denunció un retraso en la decisión", phase: "evaluacion" },
  rca_favourable: { label: "Aprobado", phase: "decidido" },
  rca_unfavourable: { label: "Rechazado", phase: "decidido" },
  reclamacion_on_favourable: { label: "Se reclamó contra la aprobación", phase: "reclamos" },
  reclamacion_on_unfavourable: { label: "Se reclamó contra el rechazo", phase: "reclamos" },
  decided_on_favourable: { label: "Reclamación resuelta sobre la aprobación", phase: "reclamos" },
  decided_on_unfavourable: { label: "Reclamación resuelta sobre el rechazo", phase: "reclamos" },
  tribunal_on_favourable: {
    label: "La aprobación está en el Tribunal Ambiental",
    phase: "reclamos",
  },
  tribunal_on_unfavourable: {
    label: "El rechazo está en el Tribunal Ambiental",
    phase: "reclamos",
  },
  sentenced_on_favourable: {
    label: "El Tribunal Ambiental falló sobre la aprobación",
    phase: "reclamos",
  },
  sentenced_on_unfavourable: {
    label: "El Tribunal Ambiental falló sobre el rechazo",
    phase: "reclamos",
  },
  annulled_on_favourable: { label: "Se pidió anular la aprobación", phase: "reclamos" },
  annulled_on_unfavourable: { label: "Se pidió anular el rechazo", phase: "reclamos" },
  cassation_on_favourable: { label: "La aprobación está en la Corte Suprema", phase: "reclamos" },
  cassation_on_unfavourable: { label: "El rechazo está en la Corte Suprema", phase: "reclamos" },
  cassation_on_annulment_favourable: {
    label: "La anulación de la aprobación está en la Corte Suprema",
    phase: "reclamos",
  },
  cassation_on_annulment_unfavourable: {
    label: "La anulación del rechazo está en la Corte Suprema",
    phase: "reclamos",
  },
  reversed_to_favourable: { label: "Aprobado tras una reclamación", phase: "decidido" },
  reversed_to_unfavourable: { label: "Rechazado tras una reclamación", phase: "decidido" },
  rca_firm_unfavourable: { label: "Rechazo firme", phase: "decidido" },
  rca_firm_favourable: { label: "Aprobación firme", phase: "decidido" },
  deemed_approved: { label: "Aprobado porque venció el plazo para decidir", phase: "decidido" },
  executing: { label: "En construcción u operación", phase: "fiscalizacion" },
  lapse_verified: { label: "Se revisa si la aprobación caducó", phase: "fiscalizacion" },
  rca_lapsed: { label: "La aprobación caducó", phase: "fiscalizacion" },
  revision_underway: { label: "Se revisa la aprobación", phase: "fiscalizacion" },
  provisionally_suspended: {
    label: "Suspendido provisionalmente por la SMA",
    phase: "fiscalizacion",
  },
  sanction_procedure: {
    label: "La SMA abrió un procedimiento sancionatorio",
    phase: "fiscalizacion",
  },
  programme_filed: { label: "Presentó un programa de cumplimiento", phase: "fiscalizacion" },
  programme_running: { label: "Cumpliendo un programa de cumplimiento", phase: "fiscalizacion" },
  sanction_imposed: { label: "Sancionado por la SMA", phase: "fiscalizacion" },
  sanction_challenged: { label: "Se reclamó contra la sanción", phase: "fiscalizacion" },
  closure_in_consulta: { label: "Se consulta la clausura", phase: "fiscalizacion" },
  revocation_in_consulta: { label: "Se consulta revocar la aprobación", phase: "fiscalizacion" },
  rca_revoked: { label: "Aprobación revocada", phase: "fiscalizacion" },
};

/** A state name the API sends as text (a timeline row), in plain Spanish. */
export const stageLabel = (state: string): string =>
  Object.hasOwn(STAGE, state) ? STAGE[state as CaseState].label : state;

export const ACTOR: Record<string, string> = {
  titular: "Titular",
  sea: "SEA",
  sma: "SMA",
  oaeca: "Servicios públicos",
  citizen: "Ciudadanía",
  court: "Tribunal",
  ministers: "Comité de Ministros",
  clock: "Plazo legal",
};

export const WINDOW_KIND: Record<WindowKind, string> = {
  pac: "Participación ciudadana",
  pac_new_round: "Nueva ronda de participación ciudadana",
  pcpi: "Consulta indígena",
  pcpi_new_round: "Nueva ronda de consulta indígena",
  indigenous_meetings: "Reuniones con comunidades indígenas",
};

export const WINDOW_STATUS: Record<
  WindowStatus,
  { label: string; tone: "success" | "info" | "neutral" }
> = {
  open: { label: "Abierta", tone: "success" },
  upcoming: { label: "Próxima", tone: "info" },
  closed: { label: "Cerrada", tone: "neutral" },
  unscheduled: { label: "Sin fecha", tone: "neutral" },
};

const DAY = new Intl.DateTimeFormat("es-CL", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});
const MOMENT = new Intl.DateTimeFormat("es-CL", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "America/Santiago",
});

/** A calendar day from the API (`2026-12-06`), as "6 de diciembre de 2026". */
export const day = (iso: string) => DAY.format(new Date(`${iso}T00:00:00Z`));
/** A timestamp from the API, as its day in Chile. */
export const moment = (iso: string) => MOMENT.format(new Date(iso));
