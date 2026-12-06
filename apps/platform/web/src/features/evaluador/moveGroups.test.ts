import { describe, expect, it } from "vitest";

import type { Case, Move } from "./data";
import { guardLabel } from "./labels";
import { MOVE_KIND, moveGroups, type MoveGroup } from "./moveGroups";

// The SEA's rows from "admitted" in the kernel TABLE (seia_fsm_gen.py), with the guards a fresh
// EIA simulation lacks. Synthetic sources: the screen shows the kernel's own, never these.
const move = (event: Move["event"], to_state: Move["to_state"], missing: string[] = []): Move => ({
  event,
  to_state,
  legal_source: `Fuente de prueba ${event}`,
  missing_guards: missing,
  inferred: false,
});

const FRESH_EIA: Pick<Case, "state" | "facts" | "enabled"> = {
  state: "admitted",
  facts: ["is_eia", "pac_due", "pac_open"],
  enabled: [
    move("issue_icsara", "awaiting_adenda"),
    move("issue_ice", "ice_issued", ["participation_closed"]),
    move("terminate_early", "early_terminated", ["within_early_termination_window"]),
    move("publish_dia_list", "admitted", ["is_dia"]),
    move("close_pac", "admitted"),
    move("open_pcpi", "admitted", ["indigenous_directly_affected"]),
    move("hold_indigenous_meetings", "admitted", ["indigenous_land_nearby"]),
    move("open_invalidacion", "admitted"),
    move("reject_invalidacion", "admitted"),
    move("reject_reposicion", "admitted"),
  ],
};

const group = (groups: readonly MoveGroup[], heading: string) => {
  const found = groups.find((g) => g.heading === heading);
  if (found === undefined) throw new Error(`no group ${heading}`);
  return found;
};
const events = (g: MoveGroup) => g.moves.map((m) => m.move.event);

describe("moveGroups", () => {
  const groups = moveGroups(FRESH_EIA);

  it("returns the four groups in order, with their headings", () => {
    expect(groups.map((g) => g.heading)).toEqual([
      "Ahora te toca",
      "Otras acciones",
      "Aún no disponibles",
      "Más opciones",
    ]);
    expect(groups.find((g) => g.heading === "Más opciones")?.collapsed).toBe(true);
  });

  it("puts the ICSARA in 'Ahora te toca' on a freshly admitted EIA", () => {
    expect(events(group(groups, "Ahora te toca"))).toEqual(["issue_icsara"]);
  });

  it("lists closing the PAC as a secondary action", () => {
    expect(events(group(groups, "Otras acciones"))).toEqual(["close_pac"]);
  });

  it("blocks the ICE on participation, naming the missing guard in Spanish", () => {
    const blocked = group(groups, "Aún no disponibles");
    const ice = blocked.moves.find((m) => m.move.event === "issue_ice");
    expect(ice?.missing).toEqual([guardLabel("participation_closed")]);
    expect(ice?.label).toBe("Emitir ICE");
    expect(events(blocked)).toEqual(["issue_ice", "open_pcpi", "hold_indigenous_meetings"]);
  });

  it("keeps invalidación, reposición and early termination in 'Más opciones'", () => {
    const more = events(group(groups, "Más opciones"));
    expect(more).toEqual([
      "terminate_early",
      "open_invalidacion",
      "reject_invalidacion",
      "reject_reposicion",
    ]);
  });

  it("hides DIA-only moves on an EIA", () => {
    const all = groups.flatMap(events);
    expect(all).not.toContain("publish_dia_list");
  });

  it("hides EIA-only moves on a DIA", () => {
    const dia = moveGroups({
      state: "admitted",
      facts: ["is_dia"],
      enabled: [
        move("publish_extract", "admitted", ["is_eia"]),
        move("publish_dia_list", "admitted"),
        move("open_pcpi", "admitted", ["is_eia", "indigenous_directly_affected"]),
      ],
    });
    expect(dia.flatMap(events)).toEqual(["publish_dia_list"]);
  });

  it("keeps an instrument guard as a missing line while the instrument is unknown", () => {
    const unknown = moveGroups({
      state: "admitted",
      facts: [],
      enabled: [move("publish_extract", "admitted", ["is_eia"])],
    });
    const blocked = group(unknown, "Aún no disponibles");
    expect(blocked.moves[0]?.missing).toEqual([guardLabel("is_eia")]);
  });

  it("returns four empty groups when nothing is offered", () => {
    const none = moveGroups({ state: "rca_favourable", facts: [], enabled: [] });
    expect(none).toHaveLength(4);
    expect(none.every((g) => g.moves.length === 0)).toBe(true);
  });

  it("classifies the organismo's moves, visa_ice among them", () => {
    expect(MOVE_KIND.visa_ice).toBe("secondary");
    expect(MOVE_KIND.agency_report).toBe("secondary");
    expect(MOVE_KIND.issue_ice).toBe("advance");
    expect(MOVE_KIND.declare_inadmissible).toBe("exceptional");
  });

  it("classifies every kernel event", () => {
    const kinds = new Set(Object.values(MOVE_KIND));
    expect([...kinds].sort()).toEqual(["advance", "exceptional", "secondary"]);
    // The Record is typed Record<Event, MoveKind>, so tsc fails on a missing event; this guards
    // against an accidental widening to Partial.
    expect(Object.keys(MOVE_KIND).length).toBeGreaterThanOrEqual(97);
  });
});
