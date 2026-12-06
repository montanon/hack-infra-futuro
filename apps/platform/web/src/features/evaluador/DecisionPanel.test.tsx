import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { caseQuery, type Case, type Move } from "./data";
import { DecisionPanel } from "./DecisionPanel";
import { ADMITTED } from "./fixtures";

const api = vi.hoisted(() => ({
  applyCaseEvent: vi.fn(),
  getCase: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));
vi.mock("@/api/client", () => api);

// The SEA's offered moves on a freshly admitted EIA (kernel TABLE rows), synthetic sources.
const move = (event: Move["event"], to_state: Move["to_state"], missing: string[] = []): Move => ({
  event,
  to_state,
  legal_source: `Fuente de prueba ${event}`,
  missing_guards: missing,
  inferred: false,
});

const FRESH_EIA: Case = {
  ...ADMITTED,
  mode: "simulation",
  facts: ["is_eia", "pac_due", "pac_open"],
  enabled: [
    move("issue_icsara", "awaiting_adenda"),
    move("issue_ice", "ice_issued", ["participation_closed"]),
    move("terminate_early", "early_terminated"),
    move("publish_dia_list", "admitted", ["is_dia"]),
    move("close_pac", "admitted"),
    move("open_invalidacion", "admitted"),
  ],
};

function show(current: Case = FRESH_EIA) {
  return renderWithQuery(
    <ToastProvider>
      <DecisionPanel current={current} actor="sea" />
    </ToastProvider>
  );
}

const section = (name: string) => screen.getByRole("region", { name });

describe("DecisionPanel", () => {
  beforeEach(() => {
    api.applyCaseEvent.mockReset();
    api.getCase.mockReset().mockResolvedValue(FRESH_EIA);
    api.newIdempotencyKey.mockReset().mockReturnValue("key-1");
  });

  it("groups the moves of an admitted EIA under the four headings, in Spanish", () => {
    show();

    const now = section("Ahora te toca");
    const icsara = within(now).getByRole("button", { name: "Emitir ICSARA" });
    expect(icsara).toHaveAttribute("data-variant", "primary");
    expect(within(now).getByText("Pasa a: Esperando Adenda")).toBeInTheDocument();
    expect(within(now).getByText("Fundamento: Fuente de prueba issue_icsara")).toBeInTheDocument();

    const other = section("Otras acciones");
    expect(
      within(other).getByRole("button", { name: "Cerrar participación ciudadana" })
    ).toBeInTheDocument();
    // Same stage before and after: no "Pasa a".
    expect(within(other).queryByText(/Pasa a:/)).not.toBeInTheDocument();

    const blocked = section("Aún no disponibles");
    expect(within(blocked).getByText("Emitir ICE")).toBeInTheDocument();
    expect(
      within(blocked).getByText("Falta acreditar: que se cierre la participación ciudadana")
    ).toBeInTheDocument();
    expect(within(blocked).queryByRole("button", { name: "Emitir ICE" })).not.toBeInTheDocument();

    // Wrong-instrument moves never show; no kernel ids on screen.
    expect(screen.queryByText("Fundamento: Fuente de prueba publish_dia_list")).toBeNull();
    expect(screen.queryByText(/participation_closed|awaiting_adenda/)).toBeNull();
  });

  it("keeps the exceptional moves collapsed under 'Más opciones' until opened", () => {
    show();

    const toggle = screen.getByRole("button", { name: /Más opciones/ });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: "Poner término anticipado" })).toBeNull();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Poner término anticipado" })).toBeInTheDocument();
  });

  it("confirms, takes the step through the kernel and says so in a toast", async () => {
    const after: Case = { ...FRESH_EIA, state: "awaiting_adenda", enabled: [] };
    api.applyCaseEvent.mockResolvedValue({ ok: true, case: after });
    const { client } = show();

    fireEvent.click(screen.getByRole("button", { name: "Emitir ICSARA" }));
    const dialog = screen.getByRole("dialog", { name: "¿Emitir ICSARA?" });
    expect(dialog).toHaveTextContent(
      "El caso pasará de «Admitido a trámite» a «Esperando Adenda»."
    );
    expect(dialog).toHaveTextContent("Fundamento: Fuente de prueba issue_icsara");
    expect(dialog).toHaveTextContent("Esto es una simulación: el expediente real no cambia.");
    expect(api.applyCaseEvent).not.toHaveBeenCalled();

    fireEvent.click(within(dialog).getByRole("button", { name: "Emitir ICSARA" }));

    const toast = await screen.findByRole("status");
    expect(toast).toHaveTextContent("Listo: Emitir ICSARA. Fuente de prueba issue_icsara");
    expect(api.applyCaseEvent).toHaveBeenCalledWith(4, {
      event: "issue_icsara",
      actor: "sea",
      idempotency_key: "key-1",
    });
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // The case view's cache holds the new case at once (and is read again), so ribbon, timeline
    // and queue follow.
    expect(client.getQueryData(caseQuery(4, "sea").queryKey)).toEqual(after);
  });

  it("shows the kernel's refusal (409) as an error toast with its reason and source", async () => {
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "faltan antecedentes", legal_source: "Fuente de prueba B" },
    });
    show();

    fireEvent.click(screen.getByRole("button", { name: "Emitir ICSARA" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Emitir ICSARA" })
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(
      "El procedimiento no permite este paso: faltan antecedentes. Fuente: Fuente de prueba B."
    );
  });

  it("says no rule applies when the refusal has no legal source", async () => {
    api.applyCaseEvent.mockResolvedValue({
      ok: false,
      rejected: { reason: "el caso cambió", legal_source: null },
    });
    show();

    fireEvent.click(screen.getByRole("button", { name: "Emitir ICSARA" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Emitir ICSARA" })
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "El procedimiento no permite este paso: el caso cambió. Fuente: ninguna regla permite este paso aquí."
    );
  });

  it("shows a failed send as an error toast, not as a refusal", async () => {
    api.applyCaseEvent.mockRejectedValue(new Error("HTTP 500"));
    show();

    fireEvent.click(screen.getByRole("button", { name: "Emitir ICSARA" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Emitir ICSARA" })
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("No se pudo enviar el paso");
    expect(alert).not.toHaveTextContent("El procedimiento no permite");
  });

  it("asks in danger tone for an exceptional move, starting on Cancelar", () => {
    show();
    fireEvent.click(screen.getByRole("button", { name: /Más opciones/ }));
    fireEvent.click(screen.getByRole("button", { name: "Poner término anticipado" }));

    const dialog = screen.getByRole("dialog", { name: "¿Poner término anticipado?" });
    expect(dialog).toHaveAttribute("data-tone", "danger");
    expect(within(dialog).getByRole("button", { name: "Cancelar" })).toHaveFocus();
  });

  it("moves focus into the dialog and gives it back on Escape", () => {
    show();
    const trigger = screen.getByRole("button", { name: "Emitir ICSARA" });
    trigger.focus();
    fireEvent.click(trigger);

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Emitir ICSARA" })).toHaveFocus();
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
    expect(api.applyCaseEvent).not.toHaveBeenCalled();
  });

  it("shows a real expediente read-only, with no actions", () => {
    show({ ...FRESH_EIA, mode: "replay" });

    expect(screen.getByText("Expediente real: solo lectura")).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("says when nothing is offered at this stage", () => {
    show({ ...FRESH_EIA, enabled: [] });

    expect(screen.getByText("Ahora no te toca en esta etapa")).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
