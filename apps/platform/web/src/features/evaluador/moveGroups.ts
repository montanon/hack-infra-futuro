// How the evaluador's offered moves are grouped on screen. Pure: the case's state, facts and the
// moves the API offers (`GET /cases/{id}?actor=`) in, four groups out. Every kernel event is
// classified in an exhaustive Record typed from the API schema, so a new kernel event fails the
// typecheck until someone decides where it goes.
import type { Case, Move } from "./data";
import { eventLabel, guardLabel } from "./labels";

type Event = Move["event"];

/**
 * - `advance`: a step of the ordinary procedure, usually moving the case to its next stage.
 * - `secondary`: a step that records something (a publication, a report, a window opened or
 *   closed) without being the case's next stage.
 * - `exceptional`: recursos, invalidación, término anticipado, desistimiento, sanctions and the
 *   courts: off the ordinary path, shown collapsed.
 */
export type MoveKind = "advance" | "secondary" | "exceptional";

export const MOVE_KIND: Record<Event, MoveKind> = {
  request_pertinencia: "advance",
  pertinencia_must_enter: "advance",
  pertinencia_need_not_enter: "advance",
  assess_listed: "advance",
  assess_not_listed: "advance",
  enter_voluntarily: "advance",
  stay_outside: "advance",
  sma_requires_entry: "exceptional",
  compliance_programme_sends_in: "exceptional",
  court_orders_entry: "exceptional",
  file_dia: "advance",
  file_eia: "advance",
  request_urgency: "secondary",
  declare_special_regime: "secondary",
  admit: "advance",
  declare_inadmissible: "exceptional",
  publish_extract: "secondary",
  publish_dia_list: "secondary",
  publish_radio_notices: "secondary",
  agency_report: "secondary",
  notify_sma_of_pas: "secondary",
  visa_ice: "secondary",
  pac_period_ends: "secondary",
  request_pac: "secondary",
  open_pac: "secondary",
  close_pac: "secondary",
  open_pcpi: "secondary",
  close_pcpi: "secondary",
  hold_indigenous_meetings: "secondary",
  issue_icsara: "advance",
  file_adenda: "advance",
  adenda_lapsed: "advance",
  open_new_participation_round: "advance",
  close_new_participation_round: "advance",
  terminate_early: "exceptional",
  file_reposicion: "exceptional",
  uphold_reposicion: "exceptional",
  reject_reposicion: "exceptional",
  termination_firm: "exceptional",
  withdraw: "exceptional",
  issue_ice: "advance",
  require_sectoral_permit: "advance",
  issue_required_permit: "advance",
  permit_deemed_granted: "advance",
  proceed_without_pronouncement: "advance",
  qualify_favourably: "advance",
  qualify_with_conditions: "advance",
  qualify_unfavourably: "advance",
  denounce_delay: "exceptional",
  certify_deemed_approval: "exceptional",
  grant_pas_environmental: "secondary",
  grant_pas_mixed: "secondary",
  deny_related_permits: "secondary",
  file_reclamacion: "exceptional",
  becomes_firm: "advance",
  reject_reclamacion: "exceptional",
  uphold_reclamacion_modifying: "exceptional",
  uphold_reclamacion_reversing: "exceptional",
  deemed_rejection: "exceptional",
  sue_in_tribunal: "exceptional",
  tribunal_confirms: "exceptional",
  tribunal_annuls: "exceptional",
  grant_injunction: "exceptional",
  appeal_interlocutory: "exceptional",
  file_casacion: "exceptional",
  supreme_court_rejects_casacion: "exceptional",
  supreme_court_upholds_casacion: "exceptional",
  file_anew: "advance",
  court_of_appeals_rules: "exceptional",
  reopen_after_annulment: "exceptional",
  request_invalidacion: "exceptional",
  open_invalidacion: "exceptional",
  reject_invalidacion: "exceptional",
  sue_on_invalidacion: "exceptional",
  report_execution_start: "advance",
  require_lapse_declaration: "exceptional",
  declare_lapse: "exceptional",
  request_revision: "exceptional",
  decide_revision: "exceptional",
  inspect: "secondary",
  order_provisional_suspension: "exceptional",
  lift_provisional_suspension: "exceptional",
  formulate_charges: "exceptional",
  file_compliance_programme: "exceptional",
  approve_compliance_programme: "exceptional",
  reject_compliance_programme: "exceptional",
  declare_programme_met: "exceptional",
  declare_programme_breached: "exceptional",
  impose_warning_or_fine: "exceptional",
  order_closure: "exceptional",
  revoke_rca: "exceptional",
  consulta_approves: "exceptional",
  consulta_rejects: "exceptional",
  claim_against_sma: "exceptional",
  pay_fine_with_discount: "exceptional",
  tribunal_upholds_sanction: "exceptional",
  tribunal_annuls_sanction: "exceptional",
};

export type MoveGroupKey = "now" | "other" | "blocked" | "more";

/** One move as the panel shows it: the move, its Spanish name and what it still lacks. */
export interface GroupedMove {
  move: Move;
  label: string;
  /** Each missing guard in Spanish, read after "Falta acreditar:". Empty when the move is ready. */
  missing: string[];
}

export interface MoveGroup {
  key: MoveGroupKey;
  heading: string;
  /** Shown closed until opened (the exceptional moves). */
  collapsed: boolean;
  moves: GroupedMove[];
}

const HEADINGS: Record<MoveGroupKey, string> = {
  now: "Ahora te toca",
  other: "Otras acciones",
  blocked: "Aún no disponibles",
  more: "Más opciones",
};

const ORDER: readonly MoveGroupKey[] = ["now", "other", "blocked", "more"];

/** The guard each instrument proves; a move needing the other one can never apply to the case. */
const INSTRUMENT_GUARDS = ["is_dia", "is_eia"] as const;

/**
 * Whether the move needs the instrument the case is not (publish_dia_list on an EIA,
 * publish_extract on a DIA). While the case has no instrument fact yet, nothing is ruled out.
 */
function wrongInstrument(move: Move, facts: ReadonlySet<string>): boolean {
  const known = INSTRUMENT_GUARDS.some((g) => facts.has(g));
  return (
    known && move.missing_guards.some((g) => (INSTRUMENT_GUARDS as readonly string[]).includes(g))
  );
}

function groupOf(move: Move): MoveGroupKey {
  const kind = MOVE_KIND[move.event];
  if (kind === "exceptional") return "more";
  if (move.missing_guards.length > 0) return "blocked";
  return kind === "advance" ? "now" : "other";
}

/**
 * The moves offered on a case, in four groups, always in the same order and all four present
 * (empty ones included, so the panel decides what to show). Within a group the API's order, which
 * is the kernel table's, is kept.
 */
export function moveGroups(c: Pick<Case, "state" | "facts" | "enabled">): MoveGroup[] {
  const facts = new Set(c.facts);
  const groups = new Map<MoveGroupKey, GroupedMove[]>(ORDER.map((k) => [k, []]));
  for (const move of c.enabled) {
    if (wrongInstrument(move, facts)) continue;
    groups.get(groupOf(move))?.push({
      move,
      label: eventLabel(move.event),
      missing: move.missing_guards.map(guardLabel),
    });
  }
  return ORDER.map((key) => ({
    key,
    heading: HEADINGS[key],
    collapsed: key === "more",
    moves: groups.get(key) ?? [],
  }));
}
