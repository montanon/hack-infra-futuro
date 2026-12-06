import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CASE, CLOSED, OPEN, openCase, PROJECT, STEP, UPCOMING, withWindows } from "./testFixtures";
import { VecinoScreen } from "./VecinoScreen";

const client = vi.hoisted(() => ({
  getCase: vi.fn(),
  getProject: vi.fn(),
  listCaseDocuments: vi.fn(),
  listCases: vi.fn(),
  isFollowingCase: vi.fn(),
  setFollowingCase: vi.fn(),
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
  client.getProject.mockResolvedValue(PROJECT);
});

/** Opens a tab of the case and returns its panel. */
async function tab(name: string) {
  fireEvent.click(await screen.findByRole("tab", { name }));
  return screen.getByRole("tabpanel");
}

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

function seeded(simulations: number[], forks: number[] = []) {
  client.listCases.mockImplementation((filters: { mode?: string }) =>
    Promise.resolve(
      filters.mode === "replay"
        ? [summary(3, "replay")]
        : [
            ...simulations.map((id) => summary(id, "simulation")),
            ...forks.map((id) => ({ ...summary(id, "simulation"), forked: true })),
          ]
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
    expect(
      await screen.findByRole("heading", { name: "Línea Sintética", level: 1 })
    ).toBeInTheDocument();
    expect(client.getCase).toHaveBeenCalledWith(14, "citizen");
  });

  it("never features a fork someone started from the real expediente, even a newer one", async () => {
    seeded([11, 14], [40]);
    window.history.replaceState(null, "", "/?screen=vecino");
    renderWithQuery(<VecinoScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));

    expect(window.location.search).toBe("?screen=vecino&caso=14");
  });

  it("puts the app's workspace under a compact featured card, and opens a case from it", async () => {
    seeded([14]);
    window.history.replaceState(null, "", "/?screen=vecino");
    renderWithQuery(
      <VecinoScreen
        workspace={(open) => (
          <button
            type="button"
            onClick={() => {
              open(7);
            }}
          >
            Fila 7
          </button>
        )}
      />
    );
    expect(await screen.findByRole("button", { name: "Ver el proyecto" })).toBeEnabled();
    expect(screen.queryByRole("heading", { name: "Proyectos que te afectan" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Fila 7" }));
    expect(window.location.search).toBe("?screen=vecino&caso=7");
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
  it("opens on Resumen: what it is, where it passes, where it stands, taking part", async () => {
    openCase();
    renderWithQuery(<VecinoScreen />);

    const tabs = await screen.findAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["Resumen", "Participa", "Historia"]);
    expect(screen.getByRole("tab", { name: "Resumen" })).toHaveAttribute("aria-selected", "true");
    expect(client.getCase).toHaveBeenCalledWith(5, "citizen");

    const what = await screen.findByRole("region", { name: "¿Qué es?" });
    expect(what).toHaveTextContent("Estudio de Impacto Ambiental (EIA)");
    expect(what).toHaveTextContent(
      "Líneas de transmisión eléctrica de alto voltaje, de Transmisora Sintética S.A. Inversión US$ 1.480 millones."
    );
    expect(within(what).getByRole("link", { name: "Ver fuente" })).toHaveAttribute(
      "href",
      "https://seia.sea.gob.cl/expediente/1"
    );
    const where = screen.getByRole("region", { name: "¿Dónde pasa?" });
    expect(where).toHaveTextContent("2 regiones · 3 comunas");
    expect(within(where).getByRole("link", { name: "Buscar en el mapa" })).toHaveAttribute(
      "href",
      "?screen=mapa"
    );
    expect(screen.getByRole("region", { name: "¿En qué va?" })).toHaveTextContent(
      "En evaluación ambiental"
    );
    expect(screen.getByRole("region", { name: "¿Puedo participar?" })).toHaveTextContent(
      "Sí, hasta el 20 de diciembre de 2026, inclusive."
    );
    expect(screen.getByText(/Lo fijará la Resolución de Calificación Ambiental/)).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Escribir mi observación" }));
    expect(screen.getByRole("tab", { name: "Participa" })).toHaveAttribute("aria-selected", "true");
    expect(await screen.findByRole("form", { name: /Observación para/ })).toBeInTheDocument();
  });

  it("leaves out the facts the API does not have", async () => {
    client.getProject.mockResolvedValue({
      ...PROJECT,
      regions: [],
      comunas: [],
      expedientes: [
        {
          ...PROJECT.expedientes[0],
          instrument: null,
          typology_name: null,
          titular_name: null,
          investment_usd: null,
          url: null,
        },
      ],
    });
    client.getCase.mockResolvedValue({ ...CASE, history: [] });
    openCase();
    renderWithQuery(<VecinoScreen />);
    await screen.findByRole("region", { name: "¿En qué va?" });
    expect(screen.queryByRole("region", { name: "¿Qué es?" })).toBeNull();
    expect(screen.queryByRole("region", { name: "¿Dónde pasa?" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Ver fuente" })).toBeNull();
    expect(screen.queryByText(/sin dato/i)).toBeNull();
  });

  it("passes the instrument and the mode to Participa", async () => {
    client.getCase.mockResolvedValue({ ...CASE, mode: "simulation" });
    openCase();
    renderWithQuery(<VecinoScreen />);
    const panel = await tab("Participa");
    expect(await within(panel).findByText("Esto es un ejercicio")).toBeInTheDocument();
    expect(within(panel).getAllByText(/Ley 19\.300/).length).toBeGreaterThan(0);
  });

  it("says a closed participation closed, with the way to the map", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, status: "closed" }])
    );
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(
      await screen.findByText("La participación cerró el 20 de diciembre de 2026.")
    ).toBeInTheDocument();
    const panel = await tab("Participa");
    expect(
      within(panel).getByText("La participación cerró el 20 de diciembre de 2026.")
    ).toBeInTheDocument();
    expect(
      within(panel).getByRole("link", { name: "Buscar proyectos abiertos en el mapa" })
    ).toHaveAttribute("href", "?screen=mapa");
    expect(within(panel).queryByRole("form")).toBeNull();
  });

  it("reads a real expediente without taking observations", async () => {
    client.getCase.mockResolvedValue({ ...CASE, mode: "replay" });
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(
      await screen.findByText(/Este es el expediente real: puedes leerlo completo/)
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Escribir mi observación" })).toBeNull();
    const panel = await tab("Participa");
    expect(within(panel).getByText(/no recibe observaciones aquí/)).toBeInTheDocument();
    expect(within(panel).queryByRole("form")).toBeNull();
  });

  it("tells the history in plain Spanish, by event, not as a repeat", async () => {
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
    const panel = await tab("Historia");
    const timeline = within(panel).getByRole("list", { name: "Historia del proyecto" });
    expect(within(timeline).getByText("El SEA acogió el proyecto a trámite")).toBeInTheDocument();
    expect(within(timeline).getByText("SEA · RSEIA art. 31")).toBeInTheDocument();
    expect(within(timeline).getByText("Se cerró la participación ciudadana")).toBeInTheDocument();
  });

  it("draws the history with the app's timeline when it gives one", async () => {
    openCase();
    renderWithQuery(
      <VecinoScreen timeline={(history) => <p>{`Línea de ${String(history.length)} pasos`}</p>} />
    );
    const panel = await tab("Historia");
    expect(within(panel).getByText("Línea de 1 pasos")).toBeInTheDocument();
  });

  it("fills the app's frame with its tabs, and goes back from it", async () => {
    openCase();
    renderWithQuery(
      <VecinoScreen
        frame={({ caseId, onBack, children }) => (
          <div>
            <button type="button" onClick={onBack}>
              {`Marco ${String(caseId)}`}
            </button>
            {children(CASE)}
          </div>
        )}
      />
    );
    expect(await screen.findByRole("tab", { name: "Resumen" })).toBeInTheDocument();
    expect(client.getCase).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Marco 5" }));
    expect(window.location.search).toBe("?screen=vecino");
  });

  it("shows an error with a retry when the case fails", async () => {
    client.getCase.mockRejectedValue(new Error("No se pudo cargar el caso 5"));
    openCase();
    renderWithQuery(<VecinoScreen />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("No se pudo cargar el proyecto");
    client.getCase.mockResolvedValue(CASE);
    fireEvent.click(within(alert).getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("tab", { name: "Resumen" })).toBeInTheDocument();
  });

  it("shows an error when the participation fails", async () => {
    participation.getCaseParticipation.mockRejectedValue(new Error("Este caso no existe."));
    openCase();
    renderWithQuery(<VecinoScreen />);
    const panel = await tab("Participa");
    expect(
      await within(panel).findByText("No se pudo cargar la participación ciudadana")
    ).toBeInTheDocument();
  });

  it("says so when there are no steps and no participation windows", async () => {
    client.getCase.mockResolvedValue({ ...CASE, history: [] });
    participation.getCaseParticipation.mockResolvedValue(withWindows([]));
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(
      await screen.findByText("Este proyecto no tiene participación ciudadana registrada.")
    ).toBeInTheDocument();
    expect(
      within(await tab("Participa")).getByText(
        "Este proyecto no tiene participación ciudadana registrada"
      )
    ).toBeInTheDocument();
    expect(within(await tab("Historia")).getByText("Aún no hay pasos registrados")).toBeVisible();
  });

  it("takes no observation in an open indigenous consultation", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([{ ...OPEN, kind: "pcpi", round: null }])
    );
    openCase();
    renderWithQuery(<VecinoScreen />);
    const panel = await tab("Participa");
    expect(await within(panel).findByText(/no recibe observaciones del público/)).toBeVisible();
    expect(within(panel).queryByRole("form")).toBeNull();
  });

  it("says when participation opens when no window is open, with no form", async () => {
    participation.getCaseParticipation.mockResolvedValue(withWindows([CLOSED, UPCOMING]));
    openCase();
    renderWithQuery(<VecinoScreen />);
    expect(await screen.findByText("Aún no: abre el 10 de enero de 2027.")).toBeInTheDocument();
    const panel = await tab("Participa");
    expect(
      within(panel).getByText("Abre el 10 de enero de 2027 y cierra el 10 de febrero de 2027.")
    ).toBeInTheDocument();
    expect(within(panel).queryByRole("form")).toBeNull();
  });

  it("goes back to the home", async () => {
    seeded([]);
    openCase();
    renderWithQuery(<VecinoScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "← Volver" }));
    expect(screen.getByRole("heading", { name: "Proyectos que te afectan" })).toBeInTheDocument();
    expect(window.location.search).toBe("?screen=vecino");
  });
});
