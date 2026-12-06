import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CASE, CLOSED, OPEN, openCase, withWindows } from "./testFixtures";
import { VecinoScreen } from "./VecinoScreen";

const client = vi.hoisted(() => ({
  getCase: vi.fn(),
  listCases: vi.fn(),
  newIdempotencyKey: vi.fn(),
}));
const participation = vi.hoisted(() => ({
  getCaseParticipation: vi.fn(),
  submitObservation: vi.fn(),
}));
vi.mock("@/api/client", () => client);
vi.mock("@/api/participation", () => participation);

let keys = 0;
beforeEach(() => {
  vi.resetAllMocks();
  keys = 0;
  client.newIdempotencyKey.mockImplementation(() => `key-${String(++keys)}`);
  client.getCase.mockResolvedValue(CASE);
  participation.getCaseParticipation.mockResolvedValue(withWindows([CLOSED, OPEN]));
});

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

describe("sending an observation", () => {
  async function write(text: string) {
    openCase();
    renderWithQuery(<VecinoScreen />);
    const form = await screen.findByRole("form", { name: /Observación para/ });
    fireEvent.change(within(form).getByRole("textbox", { name: "Tu observación" }), {
      target: { value: text },
    });
    return form;
  }

  const send = (form: HTMLElement) => {
    fireEvent.click(within(form).getByRole("button", { name: "Enviar observación" }));
  };

  it("files it in the open window and confirms it", async () => {
    participation.submitObservation.mockResolvedValue({
      ok: true,
      observation: { id: 1, participation_process_id: 31, submitted_at: "2026-12-06T15:00:00Z" },
    });
    const form = await write("  Me preocupa el agua del estero.  ");
    send(form);

    expect(await screen.findByText("Recibimos tu observación")).toBeInTheDocument();
    expect(participation.submitObservation).toHaveBeenCalledWith(
      5,
      31,
      "Me preocupa el agua del estero.",
      expect.stringMatching(/^key-/)
    );
    expect(within(form).getByRole("textbox", { name: "Tu observación" })).toHaveValue("");
    await waitFor(() => {
      expect(participation.getCaseParticipation).toHaveBeenCalledTimes(2);
    });
  });

  it("refuses a text that is too short without calling the API", async () => {
    const form = await write("corto");
    send(form);
    expect(await within(form).findByText("Escribe al menos 10 caracteres.")).toBeInTheDocument();
    expect(participation.submitObservation).not.toHaveBeenCalled();
  });

  it("keeps the refusal and the draft when the reload shows the window closed", async () => {
    participation.submitObservation.mockResolvedValue({ ok: false, reason: "not_open" });
    const form = await write("Me preocupa el agua del estero.");
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([CLOSED, { ...OPEN, status: "closed" }])
    );
    send(form);

    expect(await screen.findByText("El plazo ya no está abierto")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText("Cerrada")).toHaveLength(2);
    });
    const kept = screen.getByRole("form", { name: /Observación para/ });
    expect(screen.getByText("El plazo ya no está abierto")).toBeInTheDocument();
    expect(within(kept).getByRole("textbox", { name: "Tu observación" })).toHaveValue(
      "Me preocupa el agua del estero."
    );
    expect(within(kept).getByRole("button", { name: "Enviar observación" })).toBeDisabled();
  });

  it("hides the confirmation once the citizen writes again", async () => {
    participation.submitObservation.mockResolvedValue({
      ok: true,
      observation: { id: 1, participation_process_id: 31, submitted_at: "2026-12-06T15:00:00Z" },
    });
    const form = await write("Me preocupa el agua del estero.");
    send(form);
    await screen.findByText("Recibimos tu observación");
    const box = within(form).getByRole("textbox", { name: "Tu observación" });
    fireEvent.change(box, { target: { value: "otra" } });
    fireEvent.change(box, { target: { value: "" } });
    expect(screen.queryByText("Recibimos tu observación")).not.toBeInTheDocument();
  });

  it("shows the error and resends the same text with the same key", async () => {
    participation.submitObservation.mockRejectedValueOnce(
      new Error("No se pudo enviar tu observación. Inténtalo de nuevo.")
    );
    const form = await write("Me preocupa el agua del estero.");
    send(form);
    expect(
      await screen.findByText("No se pudo enviar tu observación. Inténtalo de nuevo.")
    ).toBeInTheDocument();

    participation.submitObservation.mockResolvedValue({
      ok: true,
      observation: { id: 1, participation_process_id: 31, submitted_at: "2026-12-06T15:00:00Z" },
    });
    send(form);
    await screen.findByText("Recibimos tu observación");
    const [first, second] = participation.submitObservation.mock.calls;
    expect(second?.[3]).toBe(first?.[3]);
  });
});
