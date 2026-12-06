import { describe, expect, it } from "vitest";

import { actorLabel, eventLabel, guardLabel, stateLabel } from "./labels";

// The kernel's guard ids, from the TABLE in apps/platform/api/platform_api/services/seia_fsm_gen.py.
// Events, states and actors are typed from the API schema, so tsc catches a missing one; guards come
// as plain strings, so this list is the check.
const KERNEL_GUARDS = [
  "actor_directly_affected",
  "actor_filed_reclamacion",
  "actor_has_standing",
  "actor_requested_invalidacion",
  "adenda_deadline_lapsed",
  "adenda_substantive",
  "art_161_pronouncement",
  "casacion_period_lapsed",
  "class_grave_or_gravisima",
  "court_period_lapsed",
  "decision_period_lapsed",
  "decision_requested",
  "denuncia_plus_5_dias",
  "five_anos_without_execution",
  "grave_repeated_infringements",
  "icsara_rounds_left",
  "indigenous_directly_affected",
  "indigenous_land_nearby",
  "infringement_found",
  "injunction_within_6_months",
  "invalidacion_pending",
  "is_dia",
  "is_eia",
  "law_before_21850",
  "law_from_21850",
  "new_round_due",
  "no_art_11_effect",
  "pac_due",
  "pac_open",
  "pac_period_lapsed",
  "pac_unopened",
  "participation_closed",
  "pas_environmental_only",
  "pas_mixed",
  "pas_requested",
  "pcpi_open",
  "permit_period_lapsed",
  "programme_not_barred",
  "rca_not_suspended",
  "reclamacion_period_lapsed",
  "reposicion_period_lapsed",
  "reversal_in_effect",
  "revision_grounds",
  "revision_hearing_held",
  "sanction_is_fine",
  "tribunal_authorised",
  "within_10_dias_of_charges",
  "within_15_dias_habiles_of_sanction",
  "within_3_anos_of_offence",
  "within_5_anos_of_notification",
  "within_5_dias_habiles_of_sanction",
  "within_5_dias_of_denuncia",
  "within_casacion_period",
  "within_court_period",
  "within_early_termination_window",
  "within_interlocutory_period",
  "within_invalidacion_period",
  "within_reclamacion_period",
  "within_reposicion_period",
];

const UNKNOWN = "some_future_kernel_value";

describe("evaluador labels", () => {
  it.each(KERNEL_GUARDS)("names the guard %s in Spanish", (guard) => {
    const label = guardLabel(guard);
    expect(label).not.toContain("_");
    expect(label).not.toBe(guardLabel(UNKNOWN));
  });

  it("names the moves that used to show their raw id", () => {
    expect(eventLabel("open_pcpi")).toBe("Abrir consulta indígena (PCPI)");
    expect(eventLabel("publish_dia_list")).not.toMatch(/publish|_/);
    expect(eventLabel("reject_invalidacion")).toBe("Rechazar la invalidación");
  });

  it("keeps the labels the screen already used", () => {
    expect(eventLabel("file_eia")).toBe("Ingresar EIA");
    expect(eventLabel("admit")).toBe("Admitir a trámite");
    expect(stateLabel("admitted")).toBe("Admitido a trámite");
  });

  it("falls back to Spanish words, never the raw id, for a value with no label yet", () => {
    for (const label of [
      eventLabel(UNKNOWN),
      stateLabel(UNKNOWN),
      actorLabel(UNKNOWN),
      guardLabel(UNKNOWN),
    ]) {
      expect(label).not.toMatch(/_|some|future|kernel value/i);
      expect(label.length).toBeGreaterThan(0);
    }
  });

  it("does not read inherited object keys as labels", () => {
    expect(eventLabel("constructor")).toBe(eventLabel(UNKNOWN));
  });
});
