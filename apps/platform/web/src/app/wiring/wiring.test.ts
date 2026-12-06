import { describe, expect, it } from "vitest";

import { SCREENS } from "../screens";
import { EVALUADOR_SCREENS } from "./evaluador";
import { TITULAR_SCREENS } from "./titular";
import { VECINO_SCREENS } from "./vecino";

const summary = (screens: typeof SCREENS) =>
  screens.map((s) => ({ id: s.id, label: s.label, roles: s.roles }));

describe("each role's wiring", () => {
  it("gives the evaluador Casos and Vista por actor", () => {
    expect(summary(EVALUADOR_SCREENS)).toEqual([
      { id: "evaluador", label: "Casos", roles: ["evaluador"] },
      { id: "vista-actores", label: "Vista por actor", roles: ["evaluador"] },
    ]);
  });

  it("gives the vecino and the titular their Mis proyectos", () => {
    expect(summary(VECINO_SCREENS)).toEqual([
      { id: "vecino", label: "Mis proyectos", roles: ["vecino"] },
    ]);
    expect(summary(TITULAR_SCREENS)).toEqual([
      { id: "titular", label: "Mis proyectos", roles: ["titular"] },
    ]);
  });

  it("keeps the screen list's order: public screens, then evaluador, vecino, titular, then ingresar", () => {
    expect(SCREENS.map((s) => s.id).slice(0, 7)).toEqual([
      "inicio",
      "mapa",
      "evaluador",
      "vista-actores",
      "vecino",
      "titular",
      "ingresar",
    ]);
    for (const s of [...EVALUADOR_SCREENS, ...VECINO_SCREENS, ...TITULAR_SCREENS])
      expect(SCREENS).toContain(s);
  });
});
