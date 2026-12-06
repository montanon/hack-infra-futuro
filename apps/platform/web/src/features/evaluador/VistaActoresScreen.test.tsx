import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Case, CaseActor } from "./data";
import { ADMIT, ADMITTED, FILED } from "./fixtures";
import { VistaActoresScreen } from "./VistaActoresScreen";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);

const FILE_ADENDA = { ...ADMIT, event: "file_adenda" as const, legal_source: "Fuente titular" };

/** The case each actor sees: the SEA may admit, the titular may file, the citizen nothing. */
function asSeenBy(c: Case, actor: CaseActor): Case {
  if (actor === "sea") return c;
  if (actor === "titular") return { ...c, enabled: c.enabled.length > 0 ? [FILE_ADENDA] : [] };
  return { ...c, enabled: [] };
}

const column = (name: string) => screen.getByRole("region", { name });

/** The screen under the app's toast provider (task 7 mounts one around the app). */
const renderScreen = () =>
  renderWithQuery(
    <ToastProvider>
      <VistaActoresScreen />
    </ToastProvider>
  );

function openCase(n: string) {
  fireEvent.change(screen.getByLabelText("Número de caso"), { target: { value: n } });
  fireEvent.click(screen.getByRole("button", { name: "Abrir" }));
}

describe("VistaActoresScreen", () => {
  beforeEach(() => {
    api.getCase.mockReset();
    api.applyCaseEvent.mockReset();
    window.history.replaceState(null, "", "/?screen=vista-actores");
  });
  afterEach(() => {
    window.history.replaceState(null, "", "/");
  });

  it("shows one case in three columns, each with that actor's moves and legal sources", async () => {
    api.getCase.mockImplementation((_id: number, actor: CaseActor) =>
      Promise.resolve(asSeenBy(FILED, actor))
    );
    renderScreen();
    openCase("4");

    const sea = column("Evaluador (SEA)");
    expect(
      await within(sea).findByRole("button", { name: "Admitir a trámite" })
    ).toBeInTheDocument();
    expect(within(sea).getByText("Fundamento: Fuente de prueba A")).toBeInTheDocument();
    const titular = column("Titular");
    expect(await within(titular).findByText("Fundamento: Fuente titular")).toBeInTheDocument();
    const vecino = column("Vecino");
    expect(await within(vecino).findByText("Ahora no te toca en esta etapa")).toBeInTheDocument();
    expect(within(vecino).getByRole("list", { name: "Historia del caso" })).toBeInTheDocument();
    expect(api.getCase.mock.calls.map((call: unknown[]) => call[1]).sort()).toEqual([
      "citizen",
      "sea",
      "titular",
    ]);
    expect(window.location.search).toContain("caso=4");
  });

  it("refreshes all three columns when one takes a move", async () => {
    let current = FILED;
    api.getCase.mockImplementation((_id: number, actor: CaseActor) =>
      Promise.resolve(asSeenBy(current, actor))
    );
    api.applyCaseEvent.mockImplementation(() => {
      current = ADMITTED;
      return Promise.resolve({ ok: true, case: ADMITTED });
    });
    renderScreen();
    openCase("4");

    fireEvent.click(
      await within(column("Evaluador (SEA)")).findByRole("button", { name: "Admitir a trámite" })
    );
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Admitir a trámite" })
    );

    for (const name of ["Vecino", "Evaluador (SEA)", "Titular"]) {
      await waitFor(() => {
        expect(within(column(name)).getByRole("group", { name: "Etapa actual" })).toHaveTextContent(
          "Admitido a trámite"
        );
      });
    }
  });

  it("opens the case named in the address", async () => {
    window.history.replaceState(null, "", "/?screen=vista-actores&caso=4");
    api.getCase.mockResolvedValue(FILED);
    renderScreen();

    expect(await within(column("Titular")).findByText("Caso 4")).toBeInTheDocument();
    expect(screen.getByLabelText("Número de caso")).toHaveValue("4");
  });

  it("shows the simulación badge on a demo run", async () => {
    api.getCase.mockResolvedValue({ ...FILED, mode: "simulation" });
    renderScreen();
    openCase("4");

    expect(await within(column("Vecino")).findByText("simulación")).toBeInTheDocument();
  });

  it("shows no badge on a replay", async () => {
    api.getCase.mockResolvedValue({ ...FILED, mode: "replay" });
    renderScreen();
    openCase("4");

    await within(column("Vecino")).findByText("Caso 4");
    expect(screen.queryByText("simulación")).not.toBeInTheDocument();
  });

  it("shows each column's failure as an error with a retry", async () => {
    api.getCase.mockImplementation((_id: number, actor: CaseActor) =>
      actor === "titular" ? Promise.reject(new Error("HTTP 500")) : Promise.resolve(FILED)
    );
    renderScreen();
    openCase("4");

    const titular = column("Titular");
    expect(await within(titular).findByText("No se pudo cargar el caso 4")).toBeInTheDocument();
    expect(within(titular).getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    expect(await within(column("Vecino")).findByText("Caso 4")).toBeInTheDocument();
  });

  it("shows loading in every column while the case is on its way", () => {
    api.getCase.mockReturnValue(new Promise(() => undefined));
    renderScreen();
    openCase("4");

    for (const name of ["Vecino", "Evaluador (SEA)", "Titular"]) {
      expect(within(column(name)).getByRole("status")).toHaveAttribute("aria-busy", "true");
    }
  });

  it("shows no columns until a case is chosen", () => {
    renderScreen();

    for (const name of ["Vecino", "Evaluador (SEA)", "Titular"]) {
      expect(screen.queryByRole("region", { name })).not.toBeInTheDocument();
    }
    expect(api.getCase).not.toHaveBeenCalled();
  });
});
