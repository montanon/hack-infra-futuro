import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AWAITING, ICSARA } from "./fixtures";
import { renderCase } from "./testRender";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  getProject: vi.fn(),
  listCaseIcsaras: vi.fn(),
  listCaseDocuments: vi.fn(),
  uploadCaseDocument: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);
vi.mock("@/api/participation", () => ({
  getCaseParticipation: vi.fn(() => Promise.reject(new Error("sin participación"))),
}));

const open = () => renderCase(vi.fn());
const dialog = () => screen.getByRole("dialog");

describe("taking a move in «Ahora te toca» (HIF-213)", () => {
  const WITHDRAW = {
    event: "withdraw" as const,
    to_state: "withdrawn" as const,
    legal_source: "Ley 19.880 art. 42",
    missing_guards: [],
    inferred: false,
  };
  const PUBLISH = {
    ...WITHDRAW,
    event: "publish_extract" as const,
    to_state: "awaiting_adenda" as const,
    legal_source: "Ley 19.300 art. 28",
  };

  beforeEach(() => {
    for (const fn of Object.values(api)) fn.mockReset();
    api.newIdempotencyKey.mockReturnValue("key-1");
    api.listCaseIcsaras.mockResolvedValue([]);
    window.localStorage.clear();
  });

  it("asks before a move, says what it does and its source, then takes it as the titular", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, state: "admitted", enabled: [PUBLISH] });
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: { ...AWAITING, enabled: [] } });
    open();

    fireEvent.click(await screen.findByRole("button", { name: "Publicar extracto" }));
    expect(api.applyCaseEvent).not.toHaveBeenCalled();
    expect(within(dialog()).getByText("¿Publicar extracto?")).toBeInTheDocument();
    expect(dialog()).toHaveTextContent(
      "El caso pasará a: ICSARA emitido: debes presentar la Adenda. Fundamento: Ley 19.300 art. 28."
    );
    fireEvent.click(within(dialog()).getByRole("button", { name: "Sí, registrar" }));

    expect(await screen.findByText("Listo: Publicar extracto")).toBeInTheDocument();
    expect(api.applyCaseEvent).toHaveBeenCalledWith(42, {
      event: "publish_extract",
      actor: "titular",
      idempotency_key: "key-1",
    });
  });

  it("says a move that keeps the stage does not change it", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [AWAITING.enabled[0]!, PUBLISH] });
    open();

    expect(await screen.findByText("Queda registrado. La etapa no cambia.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Publicar extracto" }));
    expect(dialog()).toHaveTextContent("La etapa no cambia.");
  });

  it("shows the procedure's reason and source in a toast when it refuses a move", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [WITHDRAW] });
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "el caso ya terminó", legal_source: "Ley 19.880 art. 42" },
    });
    open();

    fireEvent.click(await screen.findByText("Más opciones"));
    fireEvent.click(screen.getByRole("button", { name: "Desistir del proyecto" }));
    fireEvent.click(within(dialog()).getByRole("button", { name: "Desistir del proyecto" }));

    expect(await screen.findByText("El procedimiento no permite este paso")).toBeInTheDocument();
    expect(screen.getByText("el caso ya terminó. Fuente: Ley 19.880 art. 42.")).toBeInTheDocument();
  });

  it("sends the Adenda to the ICSARA tab and offers no button for a move that still waits", async () => {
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

    expect(await screen.findByText("Presentar la Adenda")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Presentar la Adenda" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Aún no disponibles (1)"));
    expect(screen.getByText(/Aún no puedes: falta/)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Presentar recurso de reposición" })
    ).not.toBeInTheDocument();
  });

  it("hides a move that needs the other instrument", async () => {
    api.getCase.mockResolvedValue({
      ...AWAITING,
      facts: ["is_dia"],
      enabled: [{ ...PUBLISH, missing_guards: ["is_eia"] }],
    });
    open();

    expect(
      await screen.findByText(
        "Ahora no te toca actuar. El caso espera al SEA. Te avisaremos cuando cambie."
      )
    ).toBeInTheDocument();
    expect(screen.queryByText("Publicar extracto")).not.toBeInTheDocument();
  });

  it("cancels a withdrawal without asking the kernel", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [WITHDRAW] });
    open();

    fireEvent.click(await screen.findByText("Más opciones"));
    fireEvent.click(screen.getByRole("button", { name: "Desistir del proyecto" }));
    fireEvent.click(within(dialog()).getByRole("button", { name: "Cancelar" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(api.applyCaseEvent).not.toHaveBeenCalled();
  });

  it("offers no move on the real expediente", async () => {
    api.getCase.mockResolvedValue({ ...AWAITING, mode: "replay", enabled: [PUBLISH, WITHDRAW] });
    open();

    expect(await screen.findByText("En el expediente real no se toman pasos")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Publicar extracto" })).not.toBeInTheDocument();
  });

  it("retries a failed move with the same key, and gives another move its own key", async () => {
    const RADIO = { ...PUBLISH, event: "publish_radio_notices" as const };
    api.getCase.mockResolvedValue({ ...AWAITING, enabled: [PUBLISH, RADIO] });
    // Observations loaded: the Adenda's filing bar (and its own key) stays in the ICSARA tab.
    api.listCaseIcsaras.mockResolvedValue([ICSARA]);
    api.newIdempotencyKey.mockReturnValueOnce("k1").mockReturnValueOnce("k2");
    api.applyCaseEvent
      .mockRejectedValueOnce(new Error("network"))
      .mockResolvedValue({ ok: true, case: { ...AWAITING, enabled: [PUBLISH, RADIO] } });
    open();

    const take = async (name: string) => {
      fireEvent.click(await screen.findByRole("button", { name }));
      fireEvent.click(within(dialog()).getByRole("button", { name: "Sí, registrar" }));
    };
    await take("Publicar extracto");
    expect(await screen.findByText("No se pudo registrar el paso")).toBeInTheDocument();
    await take("Publicar extracto");
    await screen.findByText("Listo: Publicar extracto");
    await take("Publicar avisos radiales");

    await waitFor(() => {
      expect(api.applyCaseEvent).toHaveBeenCalledTimes(3);
    });
    const keys = api.applyCaseEvent.mock.calls.map(
      (call) => (call[1] as { idempotency_key: string }).idempotency_key
    );
    expect(keys).toEqual(["k1", "k1", "k2"]);
  });
});
