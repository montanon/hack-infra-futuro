import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CASE, CLOSED, OPEN, openCase, PROJECT, withWindows } from "./testFixtures";
import { VecinoScreen } from "./VecinoScreen";

const client = vi.hoisted(() => ({
  getCase: vi.fn(),
  getProject: vi.fn(),
  listCases: vi.fn(),
  newIdempotencyKey: vi.fn(),
}));
const participation = vi.hoisted(() => ({
  getCaseParticipation: vi.fn(),
  submitObservation: vi.fn(),
}));
vi.mock("@/api/client", () => client);
vi.mock("@/api/participation", () => participation);

const FILED = {
  ok: true,
  observation: { id: 77, participation_process_id: 31, submitted_at: "2026-12-06T15:00:00Z" },
};

let keys = 0;
beforeEach(() => {
  vi.resetAllMocks();
  window.localStorage.clear();
  keys = 0;
  client.newIdempotencyKey.mockImplementation(() => `key-${String(++keys)}`);
  client.getCase.mockResolvedValue(CASE);
  client.getProject.mockResolvedValue(PROJECT);
  participation.getCaseParticipation.mockResolvedValue(withWindows([CLOSED, OPEN]));
});

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

/** The case page on its Participa tab, where the windows and the form are. */
async function renderParticipa() {
  const view = renderWithQuery(<VecinoScreen />);
  fireEvent.click(await screen.findByRole("tab", { name: "Participa" }));
  return view;
}

async function openForm() {
  openCase();
  const view = await renderParticipa();
  const form = await screen.findByRole("form", { name: /Observación para/ });
  return { form, view };
}

const box = (form: HTMLElement) => within(form).getByRole("textbox", { name: "Tu observación" });

function type(form: HTMLElement, name: string, value: string) {
  fireEvent.change(within(form).getByRole("textbox", { name }), { target: { value } });
}

function checkAll(form: HTMLElement) {
  for (const criterion of within(form).getAllByRole("checkbox")) fireEvent.click(criterion);
}

async function write(text: string) {
  const { form, view } = await openForm();
  fireEvent.change(box(form), { target: { value: text } });
  return { form, view };
}

const send = (form: HTMLElement) => {
  fireEvent.click(within(form).getByRole("button", { name: "Enviar observación" }));
};

async function confirmSend(form: HTMLElement) {
  checkAll(form);
  send(form);
  const dialog = await screen.findByRole("dialog", { name: "¿Enviar tu observación?" });
  fireEvent.click(within(dialog).getByRole("button", { name: "Enviar" }));
}

describe("the guided observation", () => {
  it("composes the four answers into a text the citizen can edit", async () => {
    const { form } = await openForm();
    type(form, "¿Qué te preocupa?", "el agua del estero");
    type(form, "¿Dónde?", "en Til Til");
    type(form, "¿Qué parte del proyecto?", "la torre 120");
    type(form, "¿Qué le pides al SEA?", "que exija un estudio hidrológico");
    expect(box(form)).toHaveValue(
      "Me preocupa el agua del estero.\nDónde: en Til Til.\nParte del proyecto: la torre 120.\n" +
        "Le pido al SEA que exija un estudio hidrológico."
    );

    fireEvent.change(box(form), { target: { value: "Mi propio texto sobre el agua." } });
    type(form, "¿Dónde?", "en Lampa");
    expect(box(form)).toHaveValue("Mi propio texto sobre el agua.");
  });

  it("asks for the three criteria before opening the confirmation", async () => {
    const { form } = await write("Me preocupa el agua del estero.");
    expect(within(form).getAllByRole("checkbox")).toHaveLength(3);
    expect(within(form).getByRole("checkbox", { name: /fundamentada/ })).toBeInTheDocument();
    expect(
      within(form).getByRole("checkbox", { name: /evaluación ambiental del proyecto/ })
    ).toBeInTheDocument();
    expect(within(form).getByRole("checkbox", { name: /legible y clara/ })).toBeInTheDocument();

    send(form);
    expect(await within(form).findByText(/Marca los tres criterios/)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    checkAll(form);
    send(form);
    expect(screen.getByRole("dialog", { name: "¿Enviar tu observación?" })).toHaveTextContent(
      "Me preocupa el agua del estero."
    );
    expect(participation.submitObservation).not.toHaveBeenCalled();
  });

  it("keeps the draft when the citizen goes back to writing", async () => {
    const { form } = await write("Me preocupa el agua del estero.");
    checkAll(form);
    send(form);
    fireEvent.click(screen.getByRole("button", { name: "Seguir escribiendo" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(box(form)).toHaveValue("Me preocupa el agua del estero.");
    expect(participation.submitObservation).not.toHaveBeenCalled();
  });

  it("says the legal length is the law's rule, not this window's", async () => {
    await openForm();
    const note = screen.getByRole("note", { name: "Lo que dice la ley" });
    expect(note).toHaveTextContent("60 días");
    expect(note).toHaveTextContent("Ley 19.300, art. 29");
    expect(note).toHaveTextContent(/fechas de esta etapa son las de arriba/);
  });
});

describe("sending an observation", () => {
  it("confirms, files it and shows a receipt with its number and dates", async () => {
    participation.submitObservation.mockResolvedValue(FILED);
    const { form } = await write("  Me preocupa el agua del estero.  ");
    await confirmSend(form);

    const receipt = await screen.findByRole("region", { name: "Recibimos tu observación" });
    expect(participation.submitObservation).toHaveBeenCalledWith(
      5,
      31,
      "Me preocupa el agua del estero.",
      expect.stringMatching(/^key-/)
    );
    expect(receipt).toHaveTextContent("Comprobante N.º 77");
    expect(receipt).toHaveTextContent("6 de diciembre de 2026");
    expect(receipt).toHaveTextContent("12:00");
    expect(receipt).toHaveTextContent("Participación ciudadana · ronda 1");
    expect(receipt).toHaveTextContent("Último día: 20 de diciembre de 2026");
    expect(within(receipt).getByText("Qué pasa ahora")).toBeInTheDocument();
    expect(receipt).toHaveTextContent("RCA");
    expect(receipt).toHaveTextContent("Ley 19.300, art. 20");
    expect(receipt).toHaveTextContent(/no es una presentación ante el SEA/);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => {
      expect(participation.getCaseParticipation).toHaveBeenCalledTimes(2);
    });

    fireEvent.click(within(receipt).getByRole("button", { name: "Escribir otra" }));
    expect(box(screen.getByRole("form", { name: /Observación para/ }))).toHaveValue("");
  });

  it("keeps the receipts in this browser, across a reload", async () => {
    participation.submitObservation.mockResolvedValue(FILED);
    const { form, view } = await write("Me preocupa el agua del estero.");
    await confirmSend(form);
    await screen.findByRole("region", { name: "Recibimos tu observación" });
    view.unmount();

    await openForm();
    const mine = screen.getByRole("region", { name: "Mis observaciones en este proyecto" });
    expect(mine).toHaveTextContent("Comprobante N.º 77");
    expect(mine).toHaveTextContent("Me preocupa el agua del estero.");
    expect(mine).toHaveTextContent(/solo en este navegador/);
  });

  it("refuses a text that is too short without calling the API", async () => {
    const { form } = await write("corto");
    checkAll(form);
    send(form);
    expect(await within(form).findByText("Escribe al menos 10 caracteres.")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(participation.submitObservation).not.toHaveBeenCalled();
  });

  it("keeps the refusal and the draft when the reload shows the window closed", async () => {
    participation.submitObservation.mockResolvedValue({ ok: false, reason: "not_open" });
    const { form } = await write("Me preocupa el agua del estero.");
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([CLOSED, { ...OPEN, status: "closed" }])
    );
    await confirmSend(form);

    expect(await screen.findByText("El plazo ya no está abierto")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText("Cerrada")).toHaveLength(2);
    });
    const kept = screen.getByRole("form", { name: /Observación para/ });
    expect(box(kept)).toHaveValue("Me preocupa el agua del estero.");
    expect(within(kept).getByRole("button", { name: "Enviar observación" })).toBeDisabled();
    expect(window.localStorage.length).toBe(0);
  });

  it("shows the error and resends the same text with the same key", async () => {
    participation.submitObservation.mockRejectedValueOnce(
      new Error("No se pudo enviar tu observación. Inténtalo de nuevo.")
    );
    const { form } = await write("Me preocupa el agua del estero.");
    await confirmSend(form);
    expect(
      await screen.findByText("No se pudo enviar tu observación. Inténtalo de nuevo.")
    ).toBeInTheDocument();

    participation.submitObservation.mockResolvedValue(FILED);
    send(form);
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: "Enviar" })
    );
    await screen.findByRole("region", { name: "Recibimos tu observación" });
    const [first, second] = participation.submitObservation.mock.calls;
    expect(second?.[3]).toBe(first?.[3]);
  });
});

describe("windows that take no observation", () => {
  it("shows no form in a closed window", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, status: "closed" }])
    );
    openCase();
    await renderParticipa();
    expect(await screen.findByText("Cerrada")).toBeInTheDocument();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });

  it("names an upcoming window as coming soon", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, status: "upcoming" }])
    );
    openCase();
    await renderParticipa();
    expect(await screen.findByText("Próximamente")).toBeInTheDocument();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });

  it("shows no form in an open indigenous consultation", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, kind: "pcpi", round: null }])
    );
    openCase();
    await renderParticipa();
    expect(await screen.findByText(/no recibe observaciones del público/)).toBeInTheDocument();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });
});

describe("leaving the Participa tab", () => {
  const away = async () => {
    fireEvent.click(screen.getByRole("tab", { name: "Historia" }));
    fireEvent.click(await screen.findByRole("tab", { name: "Participa" }));
  };

  it("keeps the text being written", async () => {
    await write("Me preocupa el agua del estero.");
    await away();
    expect(box(screen.getByRole("form", { name: /Observación para/ }))).toHaveValue(
      "Me preocupa el agua del estero."
    );
  });

  it("keeps the receipt of a sent observation, so it is not sent twice", async () => {
    participation.submitObservation.mockResolvedValue(FILED);
    const { form } = await write("Me preocupa el agua del estero.");
    await confirmSend(form);
    await screen.findByRole("region", { name: "Recibimos tu observación" });
    await away();
    expect(screen.getByRole("region", { name: "Recibimos tu observación" })).toHaveTextContent(
      "Comprobante N.º 77"
    );
  });
});
