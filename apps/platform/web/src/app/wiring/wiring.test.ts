import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { screen } from "@testing-library/react";
import { createElement, Suspense } from "react";
import { describe, expect, it, vi } from "vitest";

import { SCREENS } from "../screens";
import { EVALUADOR_SCREENS } from "./evaluador";
import { TITULAR_SCREENS } from "./titular";
import { VECINO_SCREENS } from "./vecino";

const api = vi.hoisted(() => ({
  listCases: vi.fn(),
  getCase: vi.fn(),
  getProject: vi.fn(),
  isFollowingCase: vi.fn(() => Promise.resolve(false)),
  setFollowingCase: vi.fn(),
  listCaseDocuments: vi.fn(() => Promise.resolve([])),
  listCaseIcsaras: vi.fn(() => Promise.resolve([])),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({
  getCaseParticipation: vi.fn(() =>
    Promise.resolve({ project_id: null, project_name: "Línea Kimal – Lo Aguirre", windows: [] })
  ),
}));

const KIMAL = {
  id: 42,
  state: "awaiting_adenda",
  mode: "simulation",
  version: 9,
  project: { id: 5, name: "Línea Kimal – Lo Aguirre" },
  seia_id: 2147000000,
  last_step_at: "2026-11-20T13:00:00Z",
  imported: false,
};

function showTitular() {
  const screenDef = TITULAR_SCREENS[0];
  if (screenDef === undefined) throw new Error("no titular screen");
  return renderWithQuery(
    createElement(
      ToastProvider,
      null,
      createElement(Suspense, { fallback: null }, createElement(screenDef.view))
    )
  );
}

/** Case 42 after the SEA's ICSARA: the titular may file the Adenda. */
const AWAITING = {
  id: 42,
  state: "awaiting_adenda",
  mode: "simulation",
  version: 3,
  facts: [],
  kernel_sha256: "f".repeat(64),
  history: [
    {
      seq: 1,
      kind: "step",
      event: "issue_icsara",
      actor: "sea",
      from_state: "admitted",
      to_state: "awaiting_adenda",
      legal_source: "RSEIA arts. 38, 50",
      guards: [],
      inferred: false,
      kernel_sha256: "f".repeat(64),
      recorded_at: "2026-12-06T05:00:00Z",
      occurred_at: "2026-11-20T13:00:00Z",
    },
  ],
  enabled: [
    {
      event: "file_adenda",
      to_state: "adenda_review",
      legal_source: "RSEIA art. 38",
      missing_guards: [],
      inferred: false,
    },
  ],
};

const summary = (screens: typeof SCREENS) =>
  screens.map((s) => ({ id: s.id, label: s.label, roles: s.roles }));

describe("each role's wiring", () => {
  it("gives the evaluador Casos, Vista por actor and Guía de revisión", () => {
    expect(summary(EVALUADOR_SCREENS)).toEqual([
      { id: "evaluador", label: "Casos", roles: ["evaluador"] },
      { id: "vista-actores", label: "Vista por actor", roles: ["evaluador"] },
      { id: "guia-revision", label: "Guía de revisión", roles: ["evaluador"] },
    ]);
  });

  it("mounts the shared case workspace as the evaluador's Casos, with «Abrir por número»", async () => {
    const view = EVALUADOR_SCREENS[0]?.view;
    if (view === undefined) throw new Error("no evaluador screen");
    renderWithQuery(
      createElement(ToastProvider, null, createElement(Suspense, null, createElement(view)))
    );

    expect(await screen.findByRole("heading", { level: 1, name: "Casos" })).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Abrir un caso" })).toBeInTheDocument();
    expect(api.listCases).toHaveBeenCalled();
  });

  it("gives the vecino their Mis proyectos, and the titular Mis proyectos, Nuevo ingreso and the untabbed Prueba ciega", () => {
    expect(summary(VECINO_SCREENS)).toEqual([
      { id: "vecino", label: "Mis proyectos", roles: ["vecino"] },
    ]);
    expect(summary(TITULAR_SCREENS)).toEqual([
      { id: "titular", label: "Mis proyectos", roles: ["titular"] },
      { id: "nuevo-ingreso", label: "Nuevo ingreso", roles: ["titular"] },
      { id: "prueba-ciega", label: "Prueba ciega", roles: ["titular"] },
    ]);
    expect(TITULAR_SCREENS.find((s) => s.id === "prueba-ciega")?.bar).toBe("none");
  });

  it("keeps the screen list's order: public screens, then evaluador, vecino, titular, then ingresar", () => {
    expect(SCREENS.map((s) => s.id).slice(0, 10)).toEqual([
      "inicio",
      "mapa",
      "evaluador",
      "vista-actores",
      "guia-revision",
      "vecino",
      "titular",
      "nuevo-ingreso",
      "prueba-ciega",
      "ingresar",
    ]);
    for (const s of [...EVALUADOR_SCREENS, ...VECINO_SCREENS, ...TITULAR_SCREENS])
      expect(SCREENS).toContain(s);
  });
});

describe("the titular's wiring", () => {
  it("lands on the shared workspace with «Te toca: Presentar la Adenda»", async () => {
    window.history.replaceState(null, "", "/?screen=titular");
    api.listCases.mockImplementation(({ mode }: { mode?: string }) =>
      Promise.resolve(mode === "simulation" ? [KIMAL] : [])
    );
    api.getCase.mockResolvedValue(AWAITING);
    showTitular();

    expect(await screen.findByText(/Te toca: Presentar la Adenda/)).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(42, "titular");
  });

  it("opens a case in the shared case page with the titular's tabs", async () => {
    window.history.replaceState(null, "", "/?screen=titular&caso=42");
    api.getCase.mockResolvedValue(AWAITING);
    showTitular();

    expect(await screen.findByRole("tab", { name: "Ahora te toca" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Preguntas del SEA (ICSARA)" })).toBeInTheDocument();
    expect(screen.getByText("SIMULACIÓN")).toBeInTheDocument();
  });
});
