import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, within } from "@testing-library/react";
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
});
