import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { aCase, step } from "../case/testFixtures";
import { openSimulation, simulateFromHere } from "../wiring/replay";
import type { StartSimulation } from "./SimulateFromHere";

const HISTORY = [
  step(1, { event: "file_eia", from_state: "to_be_filed", to_state: "filed" }),
  step(2, { event: "admit", occurred_at: "2023-04-02T15:00:00Z" }),
  step(7, {
    event: "issue_icsara",
    to_state: "awaiting_adenda",
    occurred_at: "2023-08-10T15:00:00Z",
  }),
  step(9, { event: "file_adenda", to_state: "adenda_review", occurred_at: "2024-01-15T15:00:00Z" }),
];

const REAL = aCase({ id: 31, mode: "replay", state: "adenda_review", history: HISTORY });

function show(caseData = REAL, start: StartSimulation = vi.fn()) {
  renderWithQuery(createElement(ToastProvider, null, simulateFromHere(caseData, start)));
  return start;
}

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

describe("«Simular desde aquí» on a real expediente", () => {
  it("lists the presets this case's own history reached, with their days", () => {
    show();
    const card = screen.getByRole("region", { name: "Simular desde aquí" });
    expect(card).toHaveTextContent("Recién admitido");
    expect(screen.getByRole("button", { name: /Recién admitido · 2 abr 2023/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /Con ICSARA emitido · 10 ago 2023/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /Adenda presentada · 15 ene 2024/ })).toBeVisible();
  });

  it("shows only the presets a sparser history reached", () => {
    show(aCase({ id: 8, mode: "replay", history: HISTORY.slice(0, 2) }));
    expect(screen.getByRole("button", { name: /Recién admitido/ })).toBeVisible();
    expect(screen.queryByRole("button", { name: /Con ICSARA emitido/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Adenda presentada/ })).toBeNull();
  });

  it("is not offered on a simulation, nor on a real case with no preset reached", () => {
    show(aCase({ id: 41, mode: "simulation", history: HISTORY }));
    expect(screen.queryByText("Simular desde aquí")).toBeNull();
    show(aCase({ id: 9, mode: "replay", history: HISTORY.slice(0, 1) }));
    expect(screen.queryByText("Simular desde aquí")).toBeNull();
  });

  it("asks first, then opens the simulation from the preset's step and goes to it", async () => {
    window.history.replaceState(null, "", "/?screen=evaluador&caso=31");
    const followed = vi.fn();
    window.addEventListener("popstate", followed);
    const start = show(REAL, vi.fn<StartSimulation>().mockResolvedValue({ ok: true, id: 77 }));

    fireEvent.click(screen.getByRole("button", { name: /Con ICSARA emitido/ }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent(
      "Se abrirá una simulación nueva desde el paso 7 del expediente real; el expediente real no cambia."
    );
    expect(start).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Simular" }));
    expect(start).toHaveBeenCalledWith(31, 7, expect.any(String));
    await waitFor(() => {
      expect(window.location.search).toBe("?screen=evaluador&caso=77");
    });
    expect(followed).toHaveBeenCalled();
    expect(await screen.findByText(/Simulación abierta desde el paso 7/)).toBeInTheDocument();
    window.removeEventListener("popstate", followed);
  });

  it("says why the procedure refuses the fork (409), and stays on the real case", async () => {
    window.history.replaceState(null, "", "/?screen=evaluador&caso=31");
    show(
      REAL,
      vi.fn<StartSimulation>().mockResolvedValue({
        ok: false,
        kind: "rejected",
        reason: "falta el informe consolidado",
        legalSource: "RSEIA art. 44",
      })
    );
    fireEvent.click(screen.getByRole("button", { name: /Recién admitido/ }));
    fireEvent.click(screen.getByRole("button", { name: "Simular" }));

    expect(
      await screen.findByText(
        "El procedimiento no permite este paso: falta el informe consolidado. Fuente: RSEIA art. 44."
      )
    ).toBeInTheDocument();
    expect(window.location.search).toBe("?screen=evaluador&caso=31");
  });

  it("tells a role that may not evaluate that only the evaluator may (403)", async () => {
    show(REAL, vi.fn<StartSimulation>().mockResolvedValue({ ok: false, kind: "forbidden" }));
    fireEvent.click(screen.getByRole("button", { name: /Recién admitido/ }));
    fireEvent.click(screen.getByRole("button", { name: "Simular" }));

    expect(
      await screen.findByText("Solo quien evalúa puede iniciar una simulación.")
    ).toBeInTheDocument();
  });

  it("retries a failed call with the same key, so a fork the server did open is not opened twice", async () => {
    const start = show(
      REAL,
      vi
        .fn<StartSimulation>()
        .mockRejectedValueOnce(new Error("HTTP 502"))
        .mockResolvedValueOnce({ ok: true, id: 78 })
        .mockResolvedValueOnce({ ok: true, id: 79 })
    );
    const open = async () => {
      fireEvent.click(screen.getByRole("button", { name: /Recién admitido/ }));
      fireEvent.click(screen.getByRole("button", { name: "Simular" }));
      await waitFor(() => {
        expect(screen.queryByRole("dialog")).toBeNull();
      });
    };

    await open();
    await open();
    await open();

    const keys = vi.mocked(start).mock.calls.map((call) => call[2]);
    expect(keys[0]).toMatch(/.+/);
    expect(keys[1]).toBe(keys[0]); // the retry of the failed call
    expect(keys[2]).not.toBe(keys[0]); // a new simulation once the first opened
  });

  it("says it could not open the simulation when the call fails", async () => {
    show(REAL, vi.fn<StartSimulation>().mockRejectedValue(new Error("HTTP 500")));
    fireEvent.click(screen.getByRole("button", { name: /Recién admitido/ }));
    fireEvent.click(screen.getByRole("button", { name: "Simular" }));

    expect(
      await screen.findByText("No se pudo abrir la simulación. Inténtalo de nuevo.")
    ).toBeInTheDocument();
  });
});

describe("openSimulation", () => {
  it("puts the evaluador's new case in the address and lets the screens follow", () => {
    window.history.replaceState(null, "", "/?screen=evaluador&caso=31&tab=x");
    const followed = vi.fn();
    window.addEventListener("popstate", followed);
    openSimulation(77);
    expect(window.location.search).toBe("?screen=evaluador&caso=77");
    expect(followed).toHaveBeenCalledTimes(1);
    window.removeEventListener("popstate", followed);
  });
});
