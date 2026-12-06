import { describe, expect, it } from "vitest";

import type { Role } from "./roles";
import { SCREENS, visibleScreens } from "./screens";
import { type Bar, ROLE_LABEL, roleSwitchAddress, shellBar } from "./shellNav";

/** The bar a viewer of `role` sees on `currentId`, from the real screen list. */
function bar(role: Role | null, currentId: string): Bar {
  return shellBar(visibleScreens(SCREENS, role), role, currentId);
}
const labels = (b: Bar) => b.items.map((i) => i.label);
const ids = (b: Bar) => b.items.map((i) => i.id);

describe("the screen list", () => {
  it("has no ciudadanos or titulares screen any more", () => {
    expect(SCREENS.some((s) => s.id === "ciudadanos" || s.id === "titulares")).toBe(false);
  });

  it("keeps every screen id that links and sign-in return depend on", () => {
    const all = SCREENS.map((s) => s.id);
    for (const id of ["vecino", "titular", "evaluador", "vista-actores", "mapa", "inicio"]) {
      expect(all).toContain(id);
    }
    expect(all).toContain("ingresar");
  });

  it("keeps the evaluador screens for the evaluador role only", () => {
    for (const id of ["evaluador", "vista-actores"]) {
      expect(SCREENS.find((s) => s.id === id)?.roles).toEqual(["evaluador"]);
    }
  });
});

describe("the public bar", () => {
  it.each(["inicio", "mapa", "ingresar"])(
    "shows a viewer with no role only Inicio and Mapa on %s, and the way in",
    (current) => {
      const b = bar(null, current);
      expect(b.kind).toBe("public");
      expect(labels(b)).toEqual(["Inicio", "Mapa"]);
      expect(ids(b)).toEqual(["inicio", "mapa"]);
      expect(b.link).toEqual({ id: "ingresar", label: "Ingresar", leavesRole: false });
      expect(b.home).toBe("inicio");
    }
  );

  it("lists no galeria, even in development builds where the screen exists", () => {
    expect(SCREENS.some((s) => s.id === "galeria")).toBe(import.meta.env.DEV);
    expect(ids(bar(null, "galeria"))).not.toContain("galeria");
    expect(ids(bar("evaluador", "evaluador"))).not.toContain("galeria");
  });

  it.each([
    ["vecino", "vecino"],
    ["titular", "titular"],
    ["evaluador", "evaluador"],
  ] as const)(
    "frames inicio and ingresar publicly for a %s, with a way to their space",
    (role, home) => {
      for (const current of ["inicio", "ingresar"]) {
        const b = bar(role, current);
        expect(b.kind).toBe("public");
        expect(labels(b)).toEqual(["Inicio", "Mapa"]);
        expect(b.link).toEqual({ id: home, label: "Ir a mi espacio", leavesRole: false });
        expect(b.home).toBe("inicio");
      }
    }
  );
});

describe("the application bar", () => {
  it.each([
    ["vecino", "vecino", ["Mis proyectos", "Mapa"], ["vecino", "mapa"]],
    [
      "titular",
      "titular",
      ["Mis proyectos", "Nuevo ingreso", "Mapa"],
      ["titular", "nuevo-ingreso", "mapa"],
    ],
    [
      "evaluador",
      "evaluador",
      ["Casos", "Vista por actor", "Guía de revisión", "Mapa"],
      ["evaluador", "vista-actores", "guia-revision", "mapa"],
    ],
  ] as const)("shows a %s only their screens, then the map", (role, home, names, screenIds) => {
    for (const current of [home, "mapa"]) {
      const b = bar(role, current);
      expect(b.kind).toBe("app");
      expect(labels(b)).toEqual(names);
      expect(ids(b)).toEqual(screenIds);
      expect(b.home).toBe(home);
      expect(b.link).toEqual({ id: "inicio", label: "Sitio público", leavesRole: true });
    }
  });

  it("frames prueba-ciega, reached by address, in the titular's application without a tab", () => {
    const b = bar("titular", "prueba-ciega");
    expect(b.kind).toBe("app");
    expect(ids(b)).not.toContain("prueba-ciega");
  });

  it("frames vista-actores as the evaluador's application", () => {
    expect(bar("evaluador", "vista-actores").kind).toBe("app");
  });

  it("falls back to the public bar when there is no screen on show", () => {
    expect(shellBar([], null, undefined).kind).toBe("public");
    expect(shellBar([], "vecino", undefined).kind).toBe("public");
  });
});

describe("the demo role switch", () => {
  it("opens the new role's home, keeping the case and dropping ?rol=", () => {
    const next = new URL(
      roleSwitchAddress(
        "http://x.test/?screen=titular&caso=41&rol=titular&tab=icsara#top",
        "evaluador"
      )
    );
    expect(next.searchParams.get("screen")).toBe("evaluador");
    expect(next.searchParams.get("caso")).toBe("41");
    expect(next.searchParams.has("rol")).toBe(false);
    expect(next.hash).toBe("#top");
  });

  it("names each role in Spanish", () => {
    expect(ROLE_LABEL).toEqual({ vecino: "Vecino", titular: "Titular", evaluador: "Evaluador" });
  });
});
