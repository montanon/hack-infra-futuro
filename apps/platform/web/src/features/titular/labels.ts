// How the titular reads the kernel's states and events, in Spanish. A value with no entry here
// still shows, from its own words, so a new kernel constructor never breaks the screen.

const STATES: Record<string, string> = {
  idea: "Idea de proyecto",
  pertinencia_requested: "Consulta de pertinencia en curso",
  not_required: "No requiere ingresar al SEIA",
  outside_seia: "Fuera del SEIA",
  to_be_filed: "Por ingresar al SEIA",
  filed: "Ingresado, en revisión de admisibilidad",
  inadmissible: "Declarado inadmisible",
  admitted: "Admitido a evaluación",
  awaiting_adenda: "ICSARA emitido: debes presentar la Adenda",
  adenda_review: "Adenda en revisión",
  new_participation_round: "Nueva ronda de participación ciudadana",
  early_terminated: "Término anticipado",
  reposicion_pending: "Reposición pendiente",
  returned: "Devuelto",
  withdrawn: "Desistido",
  ice_issued: "ICE emitido",
  awaiting_permit: "A la espera de un permiso sectorial",
  delay_denounced: "Retraso denunciado",
  rca_favourable: "RCA favorable",
  rca_unfavourable: "RCA desfavorable",
  reclamacion_on_favourable: "Reclamación contra RCA favorable",
  reclamacion_on_unfavourable: "Reclamación contra RCA desfavorable",
  rca_firm_favourable: "RCA favorable firme",
  rca_firm_unfavourable: "RCA desfavorable firme",
  deemed_approved: "Aprobado por silencio",
  executing: "En ejecución",
};

const EVENTS: Record<string, string> = {
  request_pertinencia: "Consultar pertinencia de ingreso",
  enter_voluntarily: "Ingresar voluntariamente",
  file_dia: "Presentar una DIA",
  file_eia: "Presentar un EIA",
  admit: "Admitir a trámite",
  declare_inadmissible: "Declarar inadmisible",
  publish_extract: "Publicar extracto",
  open_pac: "Abrir participación ciudadana",
  close_pac: "Cerrar participación ciudadana",
  agency_report: "Informe de un organismo",
  issue_icsara: "Emitir ICSARA",
  file_adenda: "Presentar la Adenda",
  adenda_lapsed: "Vence el plazo de la Adenda",
  open_new_participation_round: "Abrir nueva ronda de participación",
  close_new_participation_round: "Cerrar nueva ronda de participación",
  terminate_early: "Término anticipado",
  file_reposicion: "Presentar recurso de reposición",
  withdraw: "Desistir del proyecto",
  issue_ice: "Emitir ICE",
  qualify_favourably: "Calificar favorablemente",
  qualify_with_conditions: "Calificar con condiciones",
  qualify_unfavourably: "Calificar desfavorablemente",
  file_reclamacion: "Presentar reclamación",
  denounce_delay: "Denunciar retraso",
  sue_in_tribunal: "Reclamar ante el Tribunal Ambiental",
  report_execution_start: "Informar inicio de ejecución",
  file_compliance_programme: "Presentar programa de cumplimiento",
};

const ACTORS: Record<string, string> = {
  titular: "Titular",
  sea: "SEA",
  sma: "SMA",
  oaeca: "Organismo sectorial",
  citizen: "Ciudadanía",
  court: "Tribunal",
  ministers: "Comité de Ministros",
  clock: "Plazo legal",
};

/** "awaiting_adenda" → "Awaiting adenda": the words of a value with no label yet. */
function words(value: string): string {
  const text = value.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const stateLabel = (state: string) => STATES[state] ?? words(state);
export const eventLabel = (event: string) => EVENTS[event] ?? words(event);
export const actorLabel = (actor: string) => ACTORS[actor] ?? words(actor);
