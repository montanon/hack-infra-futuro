// The kernel's names, in plain Spanish for a neighbour. Every state has a label: a new kernel state
// fails the typecheck here until it gets one.
import type { CaseState, KernelEvent, WindowKind, WindowStatus } from "./data";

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

/** What each kernel event means for a neighbour: a timeline row is named by what happened. Every
 * event has a label: a new kernel event fails the typecheck here until it gets one. */
export const EVENT: Record<KernelEvent, string> = {
  request_pertinencia: "Se consultó al SEA si el proyecto debe entrar al SEIA",
  pertinencia_must_enter: "El SEA respondió que debe entrar al SEIA",
  pertinencia_need_not_enter: "El SEA respondió que no necesita entrar al SEIA",
  assess_listed: "Se determinó que el proyecto requiere evaluación ambiental",
  assess_not_listed: "Se determinó que el proyecto no requiere evaluación ambiental",
  enter_voluntarily: "El titular decidió entrar voluntariamente al SEIA",
  stay_outside: "El proyecto quedó fuera del SEIA",
  sma_requires_entry: "La SMA exigió que entrara al SEIA",
  compliance_programme_sends_in: "Un programa de cumplimiento exigió que entrara al SEIA",
  court_orders_entry: "Un tribunal ordenó que entrara al SEIA",
  file_dia: "El titular presentó una Declaración de Impacto Ambiental (DIA)",
  file_eia: "El titular presentó un Estudio de Impacto Ambiental (EIA)",
  request_urgency: "Se pidió tramitación urgente",
  declare_special_regime: "Se declaró un régimen especial de evaluación",
  admit: "El SEA acogió el proyecto a trámite",
  declare_inadmissible: "El SEA no acogió el proyecto a trámite",
  publish_extract: "Se publicó el extracto del proyecto",
  publish_dia_list: "El proyecto apareció en la lista mensual de DIA",
  publish_radio_notices: "Se publicaron avisos radiales",
  agency_report: "Un servicio público emitió su informe",
  notify_sma_of_pas: "Se informó a la SMA de los permisos sectoriales",
  visa_ice: "Se visó el informe final de la evaluación",
  pac_period_ends: "Terminó el plazo de participación ciudadana",
  request_pac: "Se pidió abrir participación ciudadana",
  open_pac: "Se abrió la participación ciudadana",
  close_pac: "Se cerró la participación ciudadana",
  open_pcpi: "Se abrió la consulta indígena",
  close_pcpi: "Se cerró la consulta indígena",
  hold_indigenous_meetings: "Se hicieron reuniones con comunidades indígenas",
  issue_icsara: "El SEA pidió aclaraciones al titular (ICSARA)",
  file_adenda: "El titular respondió con una Adenda",
  adenda_lapsed: "Venció el plazo para la Adenda",
  open_new_participation_round: "Se abrió una nueva ronda de participación ciudadana",
  close_new_participation_round: "Se cerró la nueva ronda de participación ciudadana",
  terminate_early: "El SEA terminó la evaluación antes de tiempo",
  file_reposicion: "Se reclamó el término anticipado (reposición)",
  uphold_reposicion: "Se acogió la reposición",
  reject_reposicion: "Se rechazó la reposición",
  termination_firm: "El término anticipado quedó firme",
  withdraw: "El titular desistió",
  issue_ice: "El SEA emitió el informe final de la evaluación (ICE)",
  require_sectoral_permit: "Se exigió un permiso sectorial",
  issue_required_permit: "Se otorgó el permiso sectorial",
  permit_deemed_granted: "El permiso sectorial se dio por otorgado",
  proceed_without_pronouncement: "Se siguió sin el pronunciamiento de un servicio",
  qualify_favourably: "El proyecto fue aprobado",
  qualify_with_conditions: "El proyecto fue aprobado con condiciones",
  qualify_unfavourably: "El proyecto fue rechazado",
  denounce_delay: "Se denunció un retraso en la decisión",
  certify_deemed_approval: "Se certificó la aprobación por vencimiento del plazo",
  grant_pas_environmental: "Se otorgó un permiso ambiental sectorial",
  grant_pas_mixed: "Se otorgó un permiso ambiental sectorial mixto",
  deny_related_permits: "Se negaron permisos relacionados",
  file_reclamacion: "Se presentó una reclamación",
  request_invalidacion: "Se pidió al SEA invalidar la calificación",
  open_invalidacion: "El SEA abrió un proceso de invalidación",
  reject_invalidacion: "El SEA rechazó la invalidación",
  sue_on_invalidacion: "Se reclamó ante el Tribunal Ambiental por la invalidación",
  becomes_firm: "La decisión quedó firme",
  reject_reclamacion: "Se rechazó la reclamación",
  uphold_reclamacion_modifying: "Se acogió la reclamación y se modificó la decisión",
  uphold_reclamacion_reversing: "Se acogió la reclamación y se revirtió la decisión",
  deemed_rejection: "La reclamación se entendió rechazada por vencimiento del plazo",
  sue_in_tribunal: "Se demandó ante el Tribunal Ambiental",
  tribunal_confirms: "El Tribunal Ambiental confirmó la decisión",
  tribunal_annuls: "El Tribunal Ambiental anuló la decisión",
  grant_injunction: "Se concedió una medida cautelar",
  appeal_interlocutory: "Se apeló una resolución del tribunal",
  file_casacion: "Se recurrió a la Corte Suprema (casación)",
  supreme_court_rejects_casacion: "La Corte Suprema rechazó la casación",
  supreme_court_upholds_casacion: "La Corte Suprema acogió la casación",
  file_anew: "El titular volvió a presentar el proyecto",
  court_of_appeals_rules: "La Corte de Apelaciones falló",
  reopen_after_annulment: "Se reabrió la evaluación tras la anulación",
  report_execution_start: "El titular informó el inicio de la ejecución",
  require_lapse_declaration: "Se pidió declarar la caducidad",
  declare_lapse: "Se declaró la caducidad de la aprobación",
  request_revision: "Se pidió revisar la aprobación",
  decide_revision: "Se resolvió la revisión de la aprobación",
  inspect: "La SMA fiscalizó el proyecto",
  order_provisional_suspension: "La SMA suspendió provisionalmente el proyecto",
  lift_provisional_suspension: "Se levantó la suspensión provisional",
  formulate_charges: "La SMA formuló cargos",
  file_compliance_programme: "El titular presentó un programa de cumplimiento",
  approve_compliance_programme: "La SMA aprobó el programa de cumplimiento",
  reject_compliance_programme: "La SMA rechazó el programa de cumplimiento",
  declare_programme_met: "La SMA declaró cumplido el programa",
  declare_programme_breached: "La SMA declaró incumplido el programa",
  impose_warning_or_fine: "La SMA aplicó una amonestación o multa",
  order_closure: "La SMA ordenó la clausura",
  revoke_rca: "Se revocó la aprobación ambiental",
  consulta_approves: "El Tribunal Ambiental aprobó la medida consultada",
  consulta_rejects: "El Tribunal Ambiental rechazó la medida consultada",
  claim_against_sma: "Se reclamó contra la SMA",
  pay_fine_with_discount: "El titular pagó la multa con descuento",
  tribunal_upholds_sanction: "El Tribunal Ambiental confirmó la sanción",
  tribunal_annuls_sanction: "El Tribunal Ambiental anuló la sanción",
};

/** An event name the API sends as text (a timeline row), in plain Spanish. */
export const eventLabel = (event: string): string | null =>
  Object.hasOwn(EVENT, event) ? EVENT[event as KernelEvent] : null;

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
