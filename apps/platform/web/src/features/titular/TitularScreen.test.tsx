import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AWAITING } from "./fixtures";
import { TitularScreen } from "./TitularScreen";

const api = vi.hoisted(() => ({
  listCases: vi.fn(),
  getCase: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);

const KIMAL = {
  id: 42,
  state: "awaiting_adenda",
  mode: "live",
  version: 9,
  project: { id: 5, name: "Línea Kimal – Lo Aguirre" },
  seia_id: 2147000000,
  last_step_at: "2026-11-20T13:00:00Z",
  imported: false,
};

type Row = typeof KIMAL & { next_deadline?: string; business_days_left?: number; forked?: boolean };

/** The API's /api/cases: filtered by mode when asked, like the server. */
function serve(rows: Row[]) {
  api.listCases.mockImplementation(({ mode }: { mode?: string }) =>
    Promise.resolve(mode === undefined ? rows : rows.filter((r) => r.mode === mode))
  );
}

describe("TitularScreen", () => {
  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    window.history.replaceState(null, "", "/?screen=titular");
  });

  it("keeps the open case in the address, so a reload opens it again", async () => {
    serve([KIMAL]);
    api.getCase.mockResolvedValue(AWAITING);
    const first = renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    fireEvent.click(within(list).getByRole("button", { name: "Línea Kimal – Lo Aguirre" }));
    expect(new URLSearchParams(window.location.search).get("caso")).toBe("42");
    first.unmount();

    renderWithQuery(<TitularScreen />);
    expect(
      await screen.findByRole("heading", { name: "Línea Kimal – Lo Aguirre" })
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "← Mis proyectos" }));
    expect(new URLSearchParams(window.location.search).get("caso")).toBeNull();
    expect(await screen.findByRole("list", { name: "Mis proyectos" })).toBeInTheDocument();
  });

  it("lists the cases waiting on the titular with their state, and opens one", async () => {
    serve([
      KIMAL,
      { ...KIMAL, id: 43, project: { id: 6, name: "Parque Solar Norte" } },
      { ...KIMAL, id: 44, mode: "simulation" },
    ]);
    api.getCase.mockResolvedValue(AWAITING);
    renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    expect(api.listCases).toHaveBeenCalledWith({ actor: "titular", mode: "simulation" });
    expect(api.listCases).toHaveBeenCalledWith({ actor: "titular", mode: "live" });
    const [kimal, solar, simulated] = within(list).getAllByRole("listitem");
    expect(kimal).toHaveTextContent("ICSARA emitido: debes presentar la Adenda");
    expect(kimal).toHaveTextContent("Último paso: 20 de noviembre de 2026");
    expect(solar).toHaveTextContent("Parque Solar Norte");
    expect(kimal).not.toHaveTextContent("Simulación");
    expect(simulated).toHaveTextContent("Simulación");

    fireEvent.click(within(kimal!).getByRole("button", { name: "Línea Kimal – Lo Aguirre" }));

    expect(
      await screen.findByRole("heading", { name: "Línea Kimal – Lo Aguirre" })
    ).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(42, "titular");
    fireEvent.click(screen.getByRole("button", { name: "← Mis proyectos" }));
    expect(await screen.findByRole("list", { name: "Mis proyectos" })).toBeInTheDocument();
  });

  it("lists only the titular's own live and simulated cases, not imported or replayed history", async () => {
    serve([
      { ...KIMAL, id: 1, mode: "replay", project: { id: 1, name: "Kimal real" } },
      {
        ...KIMAL,
        id: 2,
        mode: "live",
        imported: true,
        project: { id: 2, name: "Ajeno importado" },
      },
      { ...KIMAL, id: 3, mode: "live", project: { id: 3, name: "Mi caso en curso" } },
      { ...KIMAL, id: 4, mode: "simulation", project: { id: 4, name: "Kimal simulación" } },
    ]);
    renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    const names = within(list)
      .getAllByRole("button")
      .map((b) => b.textContent);
    expect(names).toEqual(["Mi caso en curso", "Kimal simulación"]);
  });

  it("lists only the current simulation of each project, the newest one", async () => {
    serve([
      { ...KIMAL, id: 29100, mode: "simulation", state: "ice_issued" },
      { ...KIMAL, id: 29200, mode: "simulation" },
      { ...KIMAL, id: 7, mode: "simulation", project: { id: 6, name: "Parque Solar Norte" } },
      { ...KIMAL, id: 3, mode: "live", project: { id: 3, name: "Mi caso en curso" } },
    ]);
    renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows).toHaveLength(3);
    expect(list).not.toHaveTextContent("ICE emitido");
    fireEvent.click(within(list).getByRole("button", { name: "Línea Kimal – Lo Aguirre" }));
    expect(api.getCase).toHaveBeenCalledWith(29200, "titular");
  });

  it("never takes a fork started from the real expediente as the current simulation", async () => {
    serve([
      { ...KIMAL, id: 29900, mode: "simulation", forked: true },
      { ...KIMAL, id: 29200, mode: "simulation" },
    ]);
    renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    fireEvent.click(within(list).getByRole("button", { name: "Línea Kimal – Lo Aguirre" }));
    expect(api.getCase).toHaveBeenCalledWith(29200, "titular");
  });

  it("asks for live and simulated cases by mode, so a page of imports cannot crowd them out", async () => {
    const imported = Array.from({ length: 50 }, (_, i) => ({
      ...KIMAL,
      id: 1000 + i,
      mode: "replay",
      imported: true,
    }));
    const simulation = { ...KIMAL, id: 29200, mode: "simulation" };
    // Like the server: without a mode, the 50 newest, here all imports.
    api.listCases.mockImplementation(({ mode }: { mode?: string }) =>
      Promise.resolve(
        mode === undefined ? imported : [...imported, simulation].filter((r) => r.mode === mode)
      )
    );
    renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(1);
    expect(within(list).getByText("Simulación")).toBeInTheDocument();
  });

  it("says nothing waits on the titular when every case is imported or replayed", async () => {
    serve([
      { ...KIMAL, mode: "replay" },
      { ...KIMAL, id: 9, imported: true },
    ]);
    renderWithQuery(<TitularScreen />);

    expect(await screen.findByText("Ningún caso espera algo de ti")).toBeInTheDocument();
  });

  it("shows the next deadline in días hábiles when the API gives one", async () => {
    serve([{ ...KIMAL, next_deadline: "2027-02-15", business_days_left: 12 }]);
    renderWithQuery(<TitularScreen />);

    const list = await screen.findByRole("list", { name: "Mis proyectos" });
    expect(within(list).getByText("Próximo plazo: 15 de febrero de 2027")).toBeInTheDocument();
    expect(within(list).getByText("Quedan 12 días hábiles")).toBeInTheDocument();
  });

  it("says when nothing waits on the titular, instead of an empty list", async () => {
    serve([]);
    renderWithQuery(<TitularScreen />);

    expect(await screen.findByText("Ningún caso espera algo de ti")).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });

  it("shows a failed list as an error with a retry, never as empty", async () => {
    api.listCases.mockRejectedValue(new Error("No se pudieron cargar los casos."));
    renderWithQuery(<TitularScreen />);

    expect(await screen.findByText("No se pudieron cargar tus proyectos")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });
});
