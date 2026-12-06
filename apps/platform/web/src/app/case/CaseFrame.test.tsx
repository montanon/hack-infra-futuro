import { renderWithQuery } from "@hif/web/testing";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CaseFrame, LoadedCaseFrame } from "./CaseFrame";
import type { CaseFrameLoaders } from "./data";
import {
  aCase,
  aProject,
  aWindow,
  anExpediente,
  assumption,
  kimalProject,
  platformExpediente,
  step,
} from "./testFixtures";

const follow = <button type="button">Seguir</button>;

describe("the case frame", () => {
  it("frames a real expediente as read-only, with no follow button", () => {
    render(
      <CaseFrame caseData={aCase({ mode: "replay" })} title="Kimal – Lo Aguirre" follow={follow}>
        <p>Contenido del rol</p>
      </CaseFrame>
    );
    expect(
      screen.getByRole("heading", { level: 1, name: "Kimal – Lo Aguirre" })
    ).toBeInTheDocument();
    expect(screen.getByText("EXPEDIENTE REAL")).toBeInTheDocument();
    expect(
      screen.getByText("Este es el expediente real, tal como ocurrió. Solo lectura.")
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Seguir" })).not.toBeInTheDocument();
    expect(screen.getByText("Contenido del rol")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Etapas del proceso" })).toBeInTheDocument();
  });

  it("labels a forked simulation by its step, offers following it, and shows no banner", () => {
    const fork = aCase({
      id: 41,
      mode: "simulation",
      history: [assumption("simulación desde el paso 142 del expediente real #7"), step(2)],
    });
    render(
      <CaseFrame caseData={fork} title="Kimal" follow={follow}>
        <p>main</p>
      </CaseFrame>
    );
    expect(screen.getByText("SIMULACIÓN")).toBeInTheDocument();
    expect(screen.getByText(/#41 · desde el paso 142/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Seguir" })).toBeInTheDocument();
    expect(screen.queryByText(/Solo lectura/)).not.toBeInTheDocument();
  });

  it("puts the next deadline, the role's own deadlines and the project in the rail", () => {
    render(
      <CaseFrame
        caseData={aCase({ mode: "simulation" })}
        title="Kimal"
        project={aProject()}
        windows={[aWindow({ status: "open", closes_on: "2027-01-17" })]}
        deadlines={<p>Adenda vence el 20 de enero de 2027</p>}
        documents={2}
      >
        <p>main</p>
      </CaseFrame>
    );
    const rail = screen.getByRole("complementary", { name: "Información del caso" });
    expect(rail).toHaveTextContent("Próximo plazo");
    expect(rail).toHaveTextContent("Participación ciudadana cierra el 17 de enero de 2027");
    expect(rail).toHaveTextContent("Adenda vence el 20 de enero de 2027");
    expect(rail).toHaveTextContent("Transelec S.A.");
    expect(rail).toHaveTextContent("2 documentos");
  });

  it("leaves the project's facts to the role's main column when it asks: deadline and source only", () => {
    render(
      <CaseFrame
        caseData={aCase({ mode: "simulation" })}
        title="Kimal"
        project={kimalProject()}
        windows={[aWindow({ status: "open", closes_on: "2027-01-17" })]}
        documents={2}
        projectInRail={false}
      >
        <p>main</p>
      </CaseFrame>
    );
    const rail = screen.getByRole("complementary", { name: "Información del caso" });
    expect(rail).toHaveTextContent("Próximo plazo");
    expect(within(rail).queryByText("El proyecto")).not.toBeInTheDocument();
    expect(within(rail).queryByRole("heading", { name: "¿Qué es?" })).not.toBeInTheDocument();
    expect(within(rail).queryByRole("heading", { name: "¿Dónde pasa?" })).not.toBeInTheDocument();
    expect(within(rail).getByRole("link", { name: "Ver fuente" })).toHaveAttribute(
      "href",
      "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2160211381"
    );
  });

  it("asks for no source link in the rail when the project has no listed address", () => {
    render(
      <CaseFrame
        caseData={aCase({ mode: "simulation" })}
        title="Proyecto sin ficha"
        project={aProject({ expedientes: [platformExpediente("Sin ficha")] })}
        projectInRail={false}
      >
        <p>main</p>
      </CaseFrame>
    );
    const rail = screen.getByRole("complementary", { name: "Información del caso" });
    expect(rail).toHaveTextContent("No hay plazos en curso");
    expect(within(rail).queryByRole("link", { name: "Ver fuente" })).not.toBeInTheDocument();
  });

  it("names regions and comunas in title case and hides a count of zero documents", () => {
    render(
      <CaseFrame
        caseData={aCase({ mode: "simulation" })}
        title="Proyecto"
        project={aProject({
          regions: [
            { code: 2, name: "ANTOFAGASTA", roman: "II" },
            { code: 13, name: "METROPOLITANA DE SANTIAGO", roman: "XIII" },
          ],
          comunas: [{ cut: "13121", name: "PEDRO AGUIRRE CERDA", region_code: 13 }],
        })}
        documents={0}
      >
        <p>main</p>
      </CaseFrame>
    );
    const rail = screen.getByRole("complementary", { name: "Información del caso" });
    expect(rail).toHaveTextContent("Antofagasta, Metropolitana de Santiago");
    expect(rail).toHaveTextContent("Pedro Aguirre Cerda");
    expect(rail).not.toHaveTextContent("ANTOFAGASTA");
    expect(rail).not.toHaveTextContent("documento");
  });

  it("says when no deadline is running", () => {
    render(
      <CaseFrame caseData={aCase({ mode: "simulation" })} title="Kimal" windows={[]}>
        <p>main</p>
      </CaseFrame>
    );
    expect(screen.getByText("No hay plazos en curso")).toBeInTheDocument();
  });
});

describe("the frame with its data", () => {
  function loaders(): CaseFrameLoaders {
    return {
      getCase: vi.fn(() => Promise.resolve(aCase({ id: 5, mode: "replay" }))),
      getParticipation: vi.fn(() =>
        Promise.resolve({
          case_id: 5,
          project_id: 9,
          project_name: "Kimal – Lo Aguirre",
          expediente_name: null,
          windows: [aWindow({ status: "open", closes_on: "2027-01-17" })],
        })
      ),
      getProject: vi.fn(() => Promise.resolve(aProject())),
      listDocuments: vi.fn(() => Promise.resolve([])),
    };
  }

  it("keeps each viewer's copy of the case apart, so a role switch never shows another role's moves", async () => {
    const asTitular = {
      ...loaders(),
      viewer: "titular",
      getCase: vi.fn(() => Promise.resolve(aCase({ id: 5, state: "awaiting_adenda" }))),
    };
    const asEvaluador = {
      ...loaders(),
      viewer: "evaluador",
      getCase: vi.fn(() => Promise.resolve(aCase({ id: 5, state: "admitted" }))),
    };
    renderWithQuery(
      <>
        <LoadedCaseFrame caseId={5} loaders={asTitular}>
          {(c) => <p>{`titular ve ${c.state}`}</p>}
        </LoadedCaseFrame>
        <LoadedCaseFrame caseId={5} loaders={asEvaluador}>
          {(c) => <p>{`evaluador ve ${c.state}`}</p>}
        </LoadedCaseFrame>
      </>
    );
    expect(await screen.findByText("titular ve awaiting_adenda")).toBeInTheDocument();
    expect(await screen.findByText("evaluador ve admitted")).toBeInTheDocument();
    expect(asTitular.getCase).toHaveBeenCalledWith(5);
    expect(asEvaluador.getCase).toHaveBeenCalledWith(5);
  });

  it("loads the case, its participation, its project and its documents", async () => {
    const api = loaders();
    renderWithQuery(
      <LoadedCaseFrame caseId={5} loaders={api}>
        {(c) => <p>{`Caso en ${c.state}`}</p>}
      </LoadedCaseFrame>
    );
    expect(await screen.findByText("Caso en admitted")).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { level: 1, name: "Kimal – Lo Aguirre" })
    ).toBeInTheDocument();
    expect(await screen.findByText(/cierra el 17 de enero de 2027/)).toBeInTheDocument();
    expect(await screen.findAllByText(/Transelec S.A./)).not.toHaveLength(0);
    expect(api.getProject).toHaveBeenCalledWith(9);
    expect(api.listDocuments).toHaveBeenCalledWith(5);
    // No documents yet: the rail says nothing rather than "0 documentos".
    expect(screen.queryByText(/documentos?$/)).not.toBeInTheDocument();
  });

  it("shows an error with a retry when the case does not load", async () => {
    const api = { ...loaders(), getCase: vi.fn(() => Promise.reject(new Error("Sin red"))) };
    renderWithQuery(
      <LoadedCaseFrame caseId={5} loaders={api}>
        {() => <p>main</p>}
      </LoadedCaseFrame>
    );
    expect(await screen.findByText("No se pudo cargar el caso")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });
});

/** The page's header, around the h1; each card has its own header too. */
function pageHeader(): HTMLElement {
  const header = screen.getByRole("heading", { level: 1 }).closest("header");
  if (header === null) throw new Error("No page header");
  return header;
}

describe("the ficha", () => {
  const kimalCase = aCase({
    mode: "replay",
    state: "rca_favourable",
    history: [
      step(2, { event: "file_eia", from_state: "to_be_filed", to_state: "filed" }),
      step(3, { event: "issue_icsara", from_state: "admitted", to_state: "awaiting_adenda" }),
      step(4, { event: "issue_icsara", from_state: "adenda_review", to_state: "awaiting_adenda" }),
    ],
  });
  const source = "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2160211381";

  it("heads Kimal with its chips, titular, investment and source", () => {
    render(
      <CaseFrame caseData={kimalCase} project={kimalProject()}>
        <p>main</p>
      </CaseFrame>
    );
    const chips = screen.getByLabelText("Datos del expediente");
    expect(chips).toHaveTextContent("EXPEDIENTE REAL");
    expect(chips).toHaveTextContent("Aprobado");
    expect(chips).toHaveTextContent("Estudio de Impacto Ambiental (EIA)");
    expect(chips).toHaveTextContent("Líneas de transmisión eléctrica de alto voltaje");
    expect(chips).not.toHaveTextContent("b.1)");
    expect(chips).toHaveTextContent("5 regiones · 35 comunas");
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "Línea de Transmisión Eléctrica HVDC Kimal - Lo Aguirre",
      })
    ).toBeInTheDocument();
    const header = pageHeader();
    expect(header).toHaveTextContent(
      "Conexión Kimal Lo Aguirre S.A · Inversión US$ 1.480 millones · Ver fuente"
    );
    expect(within(header).getByRole("link", { name: "Ver fuente" })).toHaveAttribute(
      "href",
      source
    );
  });

  it("tells where it stands: 744 days against the legal term, and two ICSARA rounds", () => {
    render(
      <CaseFrame caseData={kimalCase} project={kimalProject()}>
        <p>main</p>
      </CaseFrame>
    );
    const days = screen.getByRole("group", { name: "días en evaluación ambiental" });
    expect(days).toHaveTextContent("744");
    expect(days).toHaveTextContent("Del 31 de octubre de 2023 al 13 de noviembre de 2025");
    expect(within(days).getByRole("link", { name: "Fuente" })).toHaveAttribute("href", source);
    const term = screen.getByRole("group", { name: "plazo legal de evaluación" });
    expect(term).toHaveTextContent("120 días hábiles");
    expect(term).toHaveTextContent("Ley 19.300, arts. 15 y 16");
    expect(within(term).getByRole("link", { name: "Fuente" })).toBeInTheDocument();
    const rounds = screen.getByRole("group", { name: "rondas de preguntas del SEA (ICSARA)" });
    expect(rounds).toHaveTextContent("2");
    expect(screen.getByRole("list", { name: "Etapas del proceso" })).toBeInTheDocument();
  });

  it("puts the project in the rail, and the footer under the page", () => {
    render(
      <CaseFrame caseData={kimalCase} project={kimalProject()}>
        <p>main</p>
      </CaseFrame>
    );
    const rail = screen.getByRole("complementary", { name: "Información del caso" });
    expect(within(rail).getByRole("heading", { name: "¿Qué es?" })).toBeInTheDocument();
    expect(within(rail).getByRole("heading", { name: "¿Dónde pasa?" })).toBeInTheDocument();
    expect(rail).toHaveTextContent("Antofagasta, Atacama, Coquimbo");
    expect(within(rail).getByRole("link", { name: "Buscar en el mapa" })).toHaveAttribute(
      "href",
      "?screen=mapa"
    );
    expect(within(rail).getByRole("link", { name: "Ver fuente" })).toHaveAttribute("href", source);
    expect(
      screen.getByText(/No reemplaza al Servicio de Evaluación Ambiental\.$/)
    ).toBeInTheDocument();
  });

  it("reads a simulation's project from its real expediente", () => {
    const kimal = kimalProject();
    const project = {
      ...kimal,
      expedientes: [platformExpediente("Sim #41"), ...kimal.expedientes],
    };
    render(
      <CaseFrame
        caseData={aCase({ mode: "simulation" })}
        project={project}
        expedienteName="Sim #41"
      >
        <p>main</p>
      </CaseFrame>
    );
    expect(screen.getByLabelText("Datos del expediente")).toHaveTextContent("Aprobado");
    expect(pageHeader()).toHaveTextContent("Inversión US$ 1.480 millones");
    expect(screen.getByRole("group", { name: "plazo legal de evaluación" })).toHaveTextContent(
      "120 días hábiles"
    );
    expect(
      screen.queryByRole("group", { name: "días en evaluación ambiental" })
    ).not.toBeInTheDocument();
  });

  it("leaves out every fact the project lacks, never saying 'sin dato'", () => {
    const bare = aProject({
      expedientes: [
        anExpediente({ seia_id: null, instrument: null, titular_name: null, filed_on: null }),
      ],
      comunas: [],
      regions: [],
    });
    render(
      <CaseFrame caseData={aCase({ mode: "replay" })} project={bare}>
        <p>main</p>
      </CaseFrame>
    );
    expect(screen.getByLabelText("Datos del expediente")).toHaveTextContent(/^EXPEDIENTE REAL$/);
    expect(screen.queryByText(/sin dato/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Inversión/)).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Ver fuente" })).not.toBeInTheDocument();
    expect(screen.queryByRole("group", { name: /días en evaluación/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("group", { name: /plazo legal/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "¿Qué es?" })).not.toBeInTheDocument();
    expect(screen.getByRole("group", { name: /rondas de preguntas/ })).toHaveTextContent("0");
  });
});
