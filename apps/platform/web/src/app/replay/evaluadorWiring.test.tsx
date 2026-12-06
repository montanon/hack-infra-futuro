// The evaluador's case page offers "Simular desde aquí" on a real expediente only, through the
// feature's startSimulation (POST /api/simulations).
import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { createElement, Suspense } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { aCase, step } from "../case/testFixtures";
import { EVALUADOR_SCREENS } from "../wiring/evaluador";

const api = vi.hoisted(() => ({
  listCases: vi.fn(() => Promise.resolve([])),
  getCase: vi.fn(),
  getProject: vi.fn(),
  isFollowingCase: vi.fn(() => Promise.resolve(false)),
  setFollowingCase: vi.fn(),
  listCaseDocuments: vi.fn(() => Promise.resolve([])),
  listCaseIcsaras: vi.fn(() => Promise.resolve([])),
  newIdempotencyKey: vi.fn(() => "key-1"),
  startSimulation: vi.fn(),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({
  getCaseParticipation: vi.fn(() =>
    Promise.resolve({ project_id: null, project_name: "Proyecto de prueba", windows: [] })
  ),
}));

const HISTORY = [
  step(1, { event: "file_dia", from_state: "to_be_filed", to_state: "filed" }),
  step(4, { event: "admit", occurred_at: "2025-06-11T15:00:00Z" }),
];

function showCase(caseId: number) {
  window.history.replaceState(null, "", `/?screen=evaluador&caso=${String(caseId)}`);
  const view = EVALUADOR_SCREENS[0]?.view;
  if (view === undefined) throw new Error("no evaluador screen");
  renderWithQuery(
    createElement(ToastProvider, null, createElement(Suspense, null, createElement(view)))
  );
}

afterEach(() => {
  window.history.replaceState(null, "", "/");
  vi.clearAllMocks();
});

describe("the evaluador's case page", () => {
  it("offers a real DIA's own presets, opens the simulation from its step and goes to it", async () => {
    api.getCase.mockResolvedValue(aCase({ id: 12, mode: "replay", history: HISTORY }));
    api.startSimulation.mockResolvedValue({
      ok: true,
      simulation: { id: 90, replay_case_id: 12, state: "admitted", upto_seq: 4 },
    });
    showCase(12);

    fireEvent.click(await screen.findByRole("button", { name: /Recién admitido · 11 jun 2025/ }));
    expect(screen.queryByRole("button", { name: /Con ICSARA emitido/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Simular" }));

    await waitFor(() => {
      expect(window.location.search).toBe("?screen=evaluador&caso=90");
    });
    expect(api.startSimulation).toHaveBeenCalledWith(12, 4, expect.any(String));
  });

  it("tells a role that may not evaluate that only the evaluator may (403)", async () => {
    api.getCase.mockResolvedValue(aCase({ id: 12, mode: "replay", history: HISTORY }));
    api.startSimulation.mockRejectedValue(
      new Error("Could not start a simulation from case 12 (HTTP 403)")
    );
    showCase(12);

    fireEvent.click(await screen.findByRole("button", { name: /Recién admitido/ }));
    fireEvent.click(screen.getByRole("button", { name: "Simular" }));

    expect(
      await screen.findByText("Solo quien evalúa puede iniciar una simulación.")
    ).toBeInTheDocument();
  });

  it("gives the kernel's reason and source when it refuses the fork (409)", async () => {
    api.getCase.mockResolvedValue(aCase({ id: 12, mode: "replay", history: HISTORY }));
    api.startSimulation.mockResolvedValue({
      ok: false,
      rejected: { step: 4, reason: "falta un antecedente", legal_source: "RSEIA art. 31" },
    });
    showCase(12);

    fireEvent.click(await screen.findByRole("button", { name: /Recién admitido/ }));
    fireEvent.click(screen.getByRole("button", { name: "Simular" }));

    expect(
      await screen.findByText(
        "El procedimiento no permite este paso: falta un antecedente. Fuente: RSEIA art. 31."
      )
    ).toBeInTheDocument();
  });

  it("offers it inside «Ahora te toca», under the read-only note, and not on the other tabs", async () => {
    api.getCase.mockResolvedValue(aCase({ id: 12, mode: "replay", history: HISTORY }));
    showCase(12);

    const panel = await screen.findByRole("tabpanel");
    expect(await within(panel).findByText("Simular desde aquí")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Historia" }));
    await waitFor(() => {
      expect(screen.queryByText("Simular desde aquí")).toBeNull();
    });
  });

  it("does not offer it on a simulation", async () => {
    api.getCase.mockResolvedValue(aCase({ id: 41, mode: "simulation", history: HISTORY }));
    showCase(41);

    expect(await screen.findByRole("tab", { name: "Ahora te toca" })).toBeInTheDocument();
    expect(screen.queryByText("Simular desde aquí")).toBeNull();
  });
});
