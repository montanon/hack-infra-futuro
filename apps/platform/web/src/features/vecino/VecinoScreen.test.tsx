import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Case, CaseParticipation, ParticipationWindow } from "./data";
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

const STEP: Case["history"][number] = {
  seq: 1,
  kind: "step",
  event: "admit",
  actor: "sea",
  from_state: "filed",
  to_state: "admitted",
  legal_source: "RSEIA art. 31",
  guards: [],
  inferred: false,
  kernel_sha256: "a".repeat(64),
  recorded_at: "2026-12-06T04:00:00Z",
  occurred_at: "2023-10-31T15:00:00Z",
};

const CASE: Case = {
  id: 5,
  state: "admitted",
  mode: "live",
  version: 1,
  facts: [],
  kernel_sha256: "a".repeat(64),
  history: [STEP],
  enabled: [],
};

const OPEN: ParticipationWindow = {
  id: 31,
  kind: "pac",
  round: 1,
  opens_on: "2026-11-20",
  closes_on: "2026-12-20",
  status: "open",
  observations: 2,
};

const UPCOMING: ParticipationWindow = {
  ...OPEN,
  id: 32,
  round: 2,
  opens_on: "2027-01-10",
  closes_on: "2027-02-10",
  status: "upcoming",
  observations: 0,
};

const CLOSED: ParticipationWindow = {
  ...OPEN,
  id: 30,
  kind: "pcpi",
  round: null,
  opens_on: "2024-01-05",
  closes_on: "2024-03-05",
  status: "closed",
  observations: 1,
};

const withWindows = (windows: ParticipationWindow[]): CaseParticipation => ({
  case_id: 5,
  project_id: 9,
  project_name: "Línea Sintética",
  expediente_name: "Línea Sintética EIA",
  windows,
});

function openCase(id = 5) {
  window.history.replaceState(null, "", `/?screen=vecino&caso=${String(id)}`);
}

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

const KIMAL = { id: 9, name: "Kimal – Lo Aguirre" };
const summary = (id: number, mode: string) => ({
  id,
  state: "admitted",
  mode,
  version: 1,
  project: KIMAL,
  seia_id: mode === "replay" ? 2160211381 : null,
  last_step_at: "2026-12-06T04:00:00Z",
  imported: mode === "replay",
  next_deadline: null,
  business_days_left: null,
});

function seeded(simulations: number[]) {
  client.listCases.mockImplementation((filters: { mode?: string }) =>
    Promise.resolve(
      filters.mode === "replay"
        ? [summary(3, "replay")]
        : simulations.map((id) => summary(id, "simulation"))
    )
  );
}

describe("the vecino home", () => {
  it("features Kimal's newest simulation and opens it", async () => {
    seeded([11, 14, 12]);
    window.history.replaceState(null, "", "/?screen=vecino");
    renderWithQuery(<VecinoScreen />);
    expect(screen.getByRole("heading", { name: "Proyectos que te afectan" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver proyectos en el mapa" })).toHaveAttribute(
      "href",
      "?screen=mapa"
    );
    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));

    expect(client.listCases).toHaveBeenCalledWith({
      seia_id: 2160211381,
      mode: "replay",
      limit: 1,
    });
    expect(client.listCases).toHaveBeenCalledWith({
      project_id: 9,
      mode: "simulation",
      limit: 100,
    });
    expect(window.location.search).toBe("?screen=vecino&caso=14");
    expect(await screen.findByRole("heading", { name: "Línea Sintética" })).toBeInTheDocument();
    expect(client.getCase).toHaveBeenCalledWith(14, "citizen");
  });

  it("says so when Kimal has no simulation yet", async () => {
    seeded([]);
    window.history.replaceState(null, "", "/?screen=vecino");
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText("Aún no hay un caso destacado")).toBeInTheDocument();
  });

  it("says so when Kimal is not seeded", async () => {
    client.listCases.mockResolvedValue([]);
    window.history.replaceState(null, "", "/?screen=vecino");
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText("Aún no hay un caso destacado")).toBeInTheDocument();
    expect(client.listCases).toHaveBeenCalledTimes(1);
  });

  it("shows an error when the cases fail to load", async () => {
    client.listCases.mockRejectedValue(new Error("No se pudieron cargar los casos."));
    window.history.replaceState(null, "", "/?screen=vecino");
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText("No se pudo cargar el caso destacado")).toBeInTheDocument();
  });

  it("ignores a case id that is not a positive number", () => {
    seeded([]);
    window.history.replaceState(null, "", "/?screen=vecino&caso=abc");
    renderWithQuery(<VecinoScreen />);
    expect(screen.getByRole("heading", { name: "Proyectos que te afectan" })).toBeInTheDocument();
    expect(client.getCase).not.toHaveBeenCalled();
  });
});

describe("a case for a neighbour", () => {
  it("shows its stage in plain Spanish, the next deadline and the timeline", async () => {
    openCase();
    renderWithQuery(<VecinoScreen />);

    expect(await screen.findByRole("heading", { name: "Línea Sintética" })).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { name: "En evaluación ambiental", level: 2 })
    ).toBeInTheDocument();
    expect(client.getCase).toHaveBeenCalledWith(5, "citizen");
    const deadline = screen.getByRole("group", { name: "Próximo plazo" });
    expect(deadline).toHaveTextContent(
      "La participación ciudadana cierra el 20 de diciembre de 2026"
    );
    const timeline = screen.getByRole("list", { name: "Historia del proyecto" });
    expect(within(timeline).getByText("El SEA acogió el proyecto a trámite")).toBeInTheDocument();
    expect(within(timeline).getByText("SEA · RSEIA art. 31")).toBeInTheDocument();
    expect(within(timeline).getByText("31 oct 2023")).toBeInTheDocument();
  });

  it("marks a simulation and shows an assumption row's legal source", async () => {
    client.getCase.mockResolvedValue({
      ...CASE,
      mode: "simulation",
      history: [
        {
          ...STEP,
          kind: "assumption",
          event: null,
          actor: null,
          to_state: null,
          from_state: "admitted",
          legal_source: "Se asume admitido: Res. 20239900150",
        },
      ],
    });
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText("Simulación")).toBeInTheDocument();
    const timeline = screen.getByRole("list", { name: "Historia del proyecto" });
    expect(within(timeline).getByText("Se asume admitido: Res. 20239900150")).toBeInTheDocument();
  });

  it("names a step that stays in its state by its event, not as a repeat", async () => {
    const closePac = {
      ...STEP,
      seq: 2,
      event: "close_pac",
      actor: "clock",
      from_state: "adenda_review",
      to_state: "adenda_review",
      legal_source: "Ley 19.300 art. 29",
    };
    client.getCase.mockResolvedValue({
      ...CASE,
      state: "adenda_review",
      history: [STEP, closePac],
    });
    openCase();
    renderWithQuery(<VecinoScreen />);
    const timeline = await screen.findByRole("list", { name: "Historia del proyecto" });
    expect(within(timeline).getByText("Se cerró la participación ciudadana")).toBeInTheDocument();
    expect(
      within(timeline).queryByText("Se revisan las respuestas del titular")
    ).not.toBeInTheDocument();
  });

  it("shows loading placeholders while the case loads", () => {
    client.getCase.mockReturnValue(new Promise(() => undefined));
    participation.getCaseParticipation.mockReturnValue(new Promise(() => undefined));
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(screen.getAllByRole("status", { name: "Cargando" }).length).toBeGreaterThanOrEqual(2);
  });

  it("shows an error with a retry when the case fails, and keeps the participation", async () => {
    client.getCase.mockRejectedValue(new Error("No se pudo cargar el caso 5"));
    openCase();
    renderWithQuery(<VecinoScreen />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("No se pudo cargar el estado del proyecto");
    client.getCase.mockResolvedValue(CASE);
    fireEvent.click(within(alert).getByRole("button", { name: "Reintentar" }));
    expect(
      await screen.findByRole("heading", { name: "En evaluación ambiental", level: 2 })
    ).toBeInTheDocument();
    expect(screen.getByRole("form", { name: /Observación para/ })).toBeInTheDocument();
  });

  it("shows an error when the participation fails", async () => {
    participation.getCaseParticipation.mockRejectedValue(new Error("Este caso no existe."));
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(
      await screen.findByText("No se pudo cargar la participación ciudadana")
    ).toBeInTheDocument();
    expect(screen.getByText("Este caso no existe.")).toBeInTheDocument();
  });

  it("says so when there are no steps and no participation windows", async () => {
    client.getCase.mockResolvedValue({ ...CASE, history: [] });
    participation.getCaseParticipation.mockResolvedValue(withWindows([]));
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText("Aún no hay pasos registrados")).toBeInTheDocument();
    expect(
      await screen.findByText("Este proyecto no tiene procesos de participación registrados")
    ).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Próximo plazo" })).toHaveTextContent(
      "No hay plazos para la ciudadanía por ahora"
    );
  });

  it("takes no observation in an open indigenous consultation", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, kind: "pcpi", round: null }])
    );
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText(/no recibe observaciones del público/)).toBeInTheDocument();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
    expect(
      screen.getByText("Ahora no hay un plazo abierto para enviar observaciones")
    ).toBeInTheDocument();
  });

  it("says an open window with no closing day is open", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, closes_on: null }])
    );
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByRole("group", { name: "Próximo plazo" })).toHaveTextContent(
      "La participación ciudadana está abierta, sin fecha de cierre informada"
    );
    expect(screen.getByRole("form", { name: /Observación para/ })).toBeInTheDocument();
  });

  it("says when participation opens when no window is open, with no form", async () => {
    participation.getCaseParticipation.mockResolvedValue(withWindows([CLOSED, UPCOMING]));
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(
      await screen.findByText("Ahora no hay un plazo abierto para enviar observaciones")
    ).toBeInTheDocument();
    expect(
      screen.getByText("Abre el 10 de enero de 2027 y cierra el 10 de febrero de 2027.")
    ).toBeInTheDocument();
    expect(
      screen.getByText("Cerró el 5 de marzo de 2024; abrió el 5 de enero de 2024.")
    ).toBeInTheDocument();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Próximo plazo" })).toHaveTextContent(
      "La participación ciudadana abre el 10 de enero de 2027"
    );
  });

  it("offers following as coming soon", async () => {
    openCase();
    renderWithQuery(<VecinoScreen />);
    const follow = await screen.findByRole("button", { name: "Seguir este proyecto" });
    expect(follow).toBeDisabled();
    expect(follow).toHaveAccessibleDescription(/Pronto/);
  });

  it("goes back to the home", async () => {
    openCase();
    renderWithQuery(<VecinoScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "← Volver" }));
    expect(screen.getByRole("heading", { name: "Proyectos que te afectan" })).toBeInTheDocument();
    expect(window.location.search).toBe("?screen=vecino");
  });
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
