import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CaseSummary } from "@/api/client";

import { EvaluadorScreen } from "./EvaluadorScreen";
import { ADMITTED, FILED } from "./fixtures";

const api = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCases: vi.fn(),
  applyCaseEvent: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);

const role = vi.hoisted(() => ({ useEvaluatorActor: vi.fn(() => "sea") }));
vi.mock("./role", () => role);

/** A case summary as `GET /api/cases?actor=` answers it. Synthetic. */
const summary = (id: number, name: string, daysLeft: number | null): CaseSummary => ({
  id,
  state: "filed",
  mode: "live",
  version: 1,
  project: { id: id * 10, name },
  seia_id: null,
  last_step_at: "2026-12-05T12:00:00Z",
  imported: false,
  forked: false,
  next_deadline: null,
  business_days_left: daysLeft,
});

/** The screen under the app's toast provider (task 7 mounts one around the app). */
const renderScreen = () =>
  renderWithQuery(
    <ToastProvider>
      <EvaluadorScreen />
    </ToastProvider>
  );

/** Click a move, then confirm it in the dialog that asks first. */
async function takeMove(name: string) {
  fireEvent.click(await screen.findByRole("button", { name }));
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name }));
}

function openCase(n: string) {
  fireEvent.change(screen.getByLabelText("Número de caso"), { target: { value: n } });
  fireEvent.click(screen.getByRole("button", { name: "Abrir" }));
}

describe("EvaluadorScreen", () => {
  beforeEach(() => {
    api.getCase.mockReset();
    api.listCases.mockReset().mockResolvedValue([]);
    api.applyCaseEvent.mockReset();
    api.newIdempotencyKey.mockReset().mockReturnValue("key-1");
    role.useEvaluatorActor.mockReturnValue("sea");
  });

  afterEach(() => {
    window.history.replaceState(null, "", "/");
  });

  it("lists the cases waiting on the SEA, nearest deadline first", async () => {
    api.listCases.mockResolvedValue([
      summary(7, "Proyecto lejano", 30),
      summary(4, "Proyecto urgente", 2),
    ]);
    renderScreen();

    const queue = await screen.findByRole("table", { name: "Casos que esperan tu decisión" });
    const rows = within(queue).getAllByRole("row").slice(1);
    expect(rows.map((row) => within(row).getAllByRole("cell")[0]?.textContent)).toEqual([
      "Proyecto urgente",
      "Proyecto lejano",
    ]);
    expect(within(queue).getByText("2 d.h.")).toBeInTheDocument();
    expect(api.listCases).toHaveBeenCalledWith({ actor: "sea" });
  });

  it("opens a case from its row in the queue", async () => {
    api.listCases.mockResolvedValue([summary(4, "Proyecto urgente", 2)]);
    api.getCase.mockResolvedValue(FILED);
    renderScreen();

    fireEvent.click(await screen.findByText("Proyecto urgente"));

    expect(await screen.findByRole("heading", { name: "Caso 4" })).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(4, "sea");
  });

  it("says when no case waits on the evaluator", async () => {
    renderScreen();

    expect(await screen.findByText("No hay casos esperando tu revisión")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows a queue that fails to load as an error with a retry, and still opens by number", async () => {
    api.listCases.mockRejectedValue(new Error("HTTP 500"));
    api.getCase.mockResolvedValue(FILED);
    renderScreen();

    expect(await screen.findByText("No se pudo cargar la lista de casos")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
    openCase("4");
    expect(await screen.findByRole("heading", { name: "Caso 4" })).toBeInTheDocument();
  });

  it("shows the queue loading while it loads", () => {
    api.listCases.mockReturnValue(new Promise(() => undefined));
    renderScreen();

    expect(screen.getByRole("status", { name: "Cargando casos" })).toHaveAttribute(
      "aria-busy",
      "true"
    );
  });

  it("reads the queue again after a step, since the case may no longer wait on the SEA", async () => {
    api.listCases.mockResolvedValue([summary(4, "Proyecto urgente", 2)]);
    api.getCase.mockResolvedValueOnce(FILED).mockResolvedValue(ADMITTED);
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: ADMITTED });
    renderScreen();

    fireEvent.click(await screen.findByText("Proyecto urgente"));
    await takeMove("Admitir a trámite");

    await waitFor(() => {
      expect(api.listCases).toHaveBeenCalledTimes(2);
    });
  });

  it("opens the case a link names (?caso=)", async () => {
    window.history.replaceState(null, "", "/?caso=4");
    api.getCase.mockResolvedValue(FILED);
    renderScreen();

    expect(await screen.findByRole("heading", { name: "Caso 4" })).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(4, "sea");
  });

  it("keeps opening a case by its number, under its own heading", async () => {
    api.getCase.mockResolvedValue(FILED);
    renderScreen();

    expect(screen.getByRole("heading", { name: "Abrir por número" })).toBeInTheDocument();
    openCase("4");
    expect(await screen.findByRole("heading", { name: "Caso 4" })).toBeInTheDocument();
  });

  it("opens a case as the signed-in actor: state, timeline and moves with their legal source", async () => {
    api.getCase.mockResolvedValue(FILED);
    renderScreen();
    openCase("4");

    expect(await screen.findByRole("heading", { name: "Caso 4" })).toBeInTheDocument();
    expect(api.getCase).toHaveBeenCalledWith(4, "sea");
    const timeline = screen.getByRole("list", { name: "Historia del caso" });
    expect(within(timeline).getByText("Ingresar EIA")).toBeInTheDocument();
    expect(within(timeline).getByText("Fundamento: Fuente de prueba C")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Admitir a trámite" })).toBeInTheDocument();
    expect(screen.getByText("Fundamento: Fuente de prueba A")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Más opciones/ }));
    expect(screen.getByText("Falta acreditar: un requisito sin nombre")).toBeInTheDocument();
  });

  it("asks for the case as an agency when the role is one", async () => {
    role.useEvaluatorActor.mockReturnValue("oaeca");
    api.getCase.mockResolvedValue(FILED);
    renderScreen();
    openCase("4");

    await screen.findByRole("heading", { name: "Caso 4" });
    expect(api.getCase).toHaveBeenCalledWith(4, "oaeca");
  });

  it("takes a move through the kernel and shows the case in its new state", async () => {
    // The server's answer before the step, then after it (the view reads the case again).
    api.getCase.mockResolvedValueOnce(FILED).mockResolvedValue(ADMITTED);
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: ADMITTED });
    renderScreen();
    openCase("4");

    await takeMove("Admitir a trámite");

    expect(
      await screen.findByText("Listo: Admitir a trámite. Fuente de prueba A")
    ).toBeInTheDocument();
    expect(api.applyCaseEvent).toHaveBeenCalledWith(4, {
      event: "admit",
      actor: "sea",
      idempotency_key: "key-1",
    });
    expect(await screen.findByText("Ahora no te toca en esta etapa")).toBeInTheDocument();
  });

  it("shows the kernel's reason and legal source when it refuses a move", async () => {
    api.getCase.mockResolvedValue(FILED);
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "faltan antecedentes", legal_source: "Fuente de prueba B" },
    });
    renderScreen();
    openCase("4");

    await takeMove("Admitir a trámite");

    expect(
      await screen.findByText(
        "El procedimiento no permite este paso: faltan antecedentes. Fuente: Fuente de prueba B."
      )
    ).toBeInTheDocument();
    // The case did not move: its stage is still the one it was filed in.
    expect(screen.getByRole("group", { name: "Etapa actual" })).toHaveTextContent("Ingresado");
  });

  it("says when no rule has the refused event in this state", async () => {
    api.getCase.mockResolvedValue(FILED);
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "el caso cambió", legal_source: null },
    });
    renderScreen();
    openCase("4");

    await takeMove("Admitir a trámite");

    expect(
      await screen.findByText(
        "El procedimiento no permite este paso: el caso cambió. Fuente: ninguna regla permite este paso aquí."
      )
    ).toBeInTheDocument();
  });

  it("shows a failed send as an error, not as a refusal", async () => {
    api.getCase.mockResolvedValue(FILED);
    api.applyCaseEvent.mockRejectedValue(new Error("HTTP 500"));
    renderScreen();
    openCase("4");

    await takeMove("Admitir a trámite");

    expect(await screen.findByText("No se pudo enviar el paso")).toBeInTheDocument();
    expect(screen.queryByText(/El procedimiento no permite/)).not.toBeInTheDocument();
  });

  it("reuses the move's idempotency key when retrying a failed send, and reads the case again after a refusal", async () => {
    api.newIdempotencyKey.mockReturnValueOnce("key-a").mockReturnValueOnce("key-b");
    api.getCase.mockResolvedValue(FILED);
    api.applyCaseEvent.mockRejectedValueOnce(new Error("HTTP 502")).mockResolvedValueOnce({
      ok: false,
      rejected: { reason: "el caso cambió", legal_source: null },
    });
    renderScreen();
    openCase("4");

    await takeMove("Admitir a trámite");
    await screen.findByText("No se pudo enviar el paso");
    await takeMove("Admitir a trámite");
    await screen.findByText(/El procedimiento no permite este paso: el caso cambió/);

    const keys = api.applyCaseEvent.mock.calls.map(
      (call: unknown[]) => (call[1] as { idempotency_key: string }).idempotency_key
    );
    expect(keys).toEqual(["key-a", "key-a"]);
    await waitFor(() => {
      expect(api.getCase).toHaveBeenCalledTimes(2);
    });
  });

  it.each(["1e3", "99999999999999999999"])("refuses the case number %s", (raw) => {
    renderScreen();
    openCase(raw);

    expect(screen.getByText("Escribe un número de caso válido.")).toBeInTheDocument();
    expect(api.getCase).not.toHaveBeenCalled();
  });

  it("shows a case that fails to load as an error with a retry", async () => {
    api.getCase.mockRejectedValue(new Error("Could not load case 9"));
    renderScreen();
    openCase("9");

    expect(await screen.findByText("No se pudo cargar el caso 9")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });

  it("shows a loading state, neither the case nor an error, while the case loads", () => {
    api.getCase.mockReturnValue(new Promise(() => undefined));
    renderScreen();
    openCase("4");

    expect(screen.getByRole("status", { name: "Cargando" })).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByRole("heading", { name: "Caso 4" })).not.toBeInTheDocument();
    expect(screen.queryByText("No se pudo cargar el caso 4")).not.toBeInTheDocument();
  });

  it("refuses a case number that is not a positive whole number, without asking the API", () => {
    renderScreen();
    openCase("abc");

    expect(screen.getByText("Escribe un número de caso válido.")).toBeInTheDocument();
    expect(api.getCase).not.toHaveBeenCalled();
  });

  it("shows an empty history as such", async () => {
    api.getCase.mockResolvedValue({ ...FILED, history: [] });
    renderScreen();
    openCase("4");

    expect(await screen.findByText("El caso aún no tiene pasos registrados")).toBeInTheDocument();
  });
});
