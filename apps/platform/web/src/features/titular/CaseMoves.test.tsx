import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseView } from "./CaseView";
import { AWAITING } from "./fixtures";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  uploadCaseDocument: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);

function open() {
  renderWithQuery(<CaseView caseId={42} title="Línea Kimal – Lo Aguirre" onBack={vi.fn()} />);
}

describe("taking a move (HIF-213)", () => {
  const WITHDRAW = {
    event: "withdraw" as const,
    to_state: "withdrawn" as const,
    legal_source: "Ley 19.880 art. 42",
    missing_guards: [],
    inferred: false,
  };

  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.newIdempotencyKey.mockReturnValue("key-1");
    window.localStorage.clear();
  });

  it("takes a move the titular may take now through the kernel, as the titular", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [AWAITING.enabled[0]!, WITHDRAW] });
    api.applyCaseEvent.mockResolvedValue({
      ok: true,
      case: { ...AWAITING, state: "withdrawn", enabled: [] },
    });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Desistir del proyecto" }));
    // Withdrawing ends the case for good: nothing is sent until the titular confirms.
    expect(api.applyCaseEvent).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Sí, desistir del proyecto" }));

    expect(await screen.findByText("Paso registrado: Desistido")).toBeInTheDocument();
    expect(api.applyCaseEvent).toHaveBeenCalledWith(42, {
      event: "withdraw",
      actor: "titular",
      idempotency_key: "key-1",
    });
  });

  it("shows the kernel's reason and legal source when it refuses a move", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [WITHDRAW] });
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: {
        reason: "withdraw in state awaiting_adenda requires: x",
        legal_source: "Ley 19.880 art. 42",
      },
    });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Desistir del proyecto" }));
    fireEvent.click(screen.getByRole("button", { name: "Sí, desistir del proyecto" }));

    expect(await screen.findByText("El procedimiento no permite este paso")).toBeInTheDocument();
    expect(screen.getByText("Fuente: Ley 19.880 art. 42")).toBeInTheDocument();
  });

  it("files the Adenda from its own tab, and offers no button for a move that still waits", async () => {
    api.getCase.mockResolvedValue({
      ...AWAITING,
      enabled: [
        AWAITING.enabled[0]!,
        {
          ...WITHDRAW,
          event: "file_reposicion" as const,
          missing_guards: ["within_reposicion_period"],
        },
      ],
    });
    open();

    const now = await screen.findByRole("list", { name: "Lo que puedes hacer ahora" });
    expect(
      within(now).queryByRole("button", { name: "Presentar la Adenda" })
    ).not.toBeInTheDocument();
    expect(
      within(now).getByText("Se presenta en «Responder ICSARA», con su PDF.")
    ).toBeInTheDocument();
    const later = screen.getByRole("list", { name: "Más adelante" });
    expect(within(later).queryByRole("button")).not.toBeInTheDocument();
  });

  it("cancels a withdrawal without asking the kernel", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [WITHDRAW] });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Desistir del proyecto" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(screen.getByRole("button", { name: "Desistir del proyecto" })).toBeInTheDocument();
    expect(api.applyCaseEvent).not.toHaveBeenCalled();
  });

  it("retries a failed move with the same key, and gives another move its own key", async () => {
    const PUBLISH = {
      ...WITHDRAW,
      event: "publish_extract" as const,
      to_state: "awaiting_adenda" as const,
    };
    const RADIO = { ...PUBLISH, event: "publish_radio_notices" as const };
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [PUBLISH, RADIO] });
    api.newIdempotencyKey.mockReturnValueOnce("k1").mockReturnValueOnce("k2");
    api.applyCaseEvent
      .mockRejectedValueOnce(new Error("network"))
      .mockResolvedValue({ ok: true, case: { ...AWAITING, enabled: [PUBLISH, RADIO] } });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Publicar extracto" }));
    expect(await screen.findByText("No se pudo registrar el paso")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Publicar extracto" }));
    await screen.findByText("Paso registrado: ICSARA emitido: debes presentar la Adenda");
    fireEvent.click(screen.getByRole("button", { name: "Publicar avisos radiales" }));

    await waitFor(() => {
      expect(api.applyCaseEvent).toHaveBeenCalledTimes(3);
    });
    const keys = api.applyCaseEvent.mock.calls.map(
      (call) => (call[1] as { idempotency_key: string }).idempotency_key
    );
    expect(keys).toEqual(["k1", "k1", "k2"]);
  });
});
