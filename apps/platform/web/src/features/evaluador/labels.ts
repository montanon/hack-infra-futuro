// Spanish names for the kernel's identifiers. Only names: every legal citation the screen shows
// is the kernel's own legal_source, never written here.

const STATES: Record<string, string> = {
  idea: "Idea",
  pertinencia_requested: "Consulta de pertinencia",
  to_be_filed: "Por ingresar",
  filed: "Ingresado",
  inadmissible: "Inadmisible",
  admitted: "Admitido a trámite",
  awaiting_adenda: "Esperando Adenda",
  adenda_review: "Revisión de Adenda",
  new_participation_round: "Nueva participación ciudadana",
  early_terminated: "Término anticipado",
  returned: "Devuelto",
  withdrawn: "Desistido",
  ice_issued: "ICE emitido",
  awaiting_permit: "Esperando permiso sectorial",
  rca_favourable: "RCA favorable",
  rca_unfavourable: "RCA desfavorable",
  deemed_approved: "Aprobado por silencio",
};

const EVENTS: Record<string, string> = {
  file_dia: "Ingresar DIA",
  file_eia: "Ingresar EIA",
  admit: "Admitir a trámite",
  declare_inadmissible: "Declarar inadmisible",
  publish_extract: "Publicar extracto",
  agency_report: "Informe de organismo sectorial",
  open_pac: "Abrir participación ciudadana",
  close_pac: "Cerrar participación ciudadana",
  issue_icsara: "Emitir ICSARA",
  file_adenda: "Ingresar Adenda",
  adenda_lapsed: "Vence plazo de Adenda",
  terminate_early: "Poner término anticipado",
  withdraw: "Desistir",
  issue_ice: "Emitir ICE",
  qualify_favourably: "Calificar favorablemente",
  qualify_with_conditions: "Calificar con condiciones",
  qualify_unfavourably: "Calificar desfavorablemente",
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

/** The identifier itself, readable, when there is no name for it yet. */
const plain = (id: string) => id.replaceAll("_", " ");

export const stateLabel = (id: string) => STATES[id] ?? plain(id);
export const eventLabel = (id: string) => EVENTS[id] ?? plain(id);
export const actorLabel = (id: string) => ACTORS[id] ?? plain(id);
