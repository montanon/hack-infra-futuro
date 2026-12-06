import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CaseTimeline } from "./CaseTimeline";
import { ProcessRibbon } from "./ProcessRibbon";
import { ProjectCard } from "./ProjectCard";
import { aProject, assumption, step } from "./testFixtures";

describe("the process ribbon", () => {
  it("shows the seven stages, the current one marked and the visited ones dated", () => {
    render(
      <ProcessRibbon
        state="awaiting_adenda"
        history={[
          step(2, {
            from_state: "filed",
            to_state: "admitted",
            occurred_at: "2023-04-02T15:00:00Z",
          }),
          step(3, {
            from_state: "admitted",
            to_state: "awaiting_adenda",
            occurred_at: "2023-06-10T15:00:00Z",
          }),
        ]}
        note="Participación abierta hasta 17 ene"
      />
    );
    const list = screen.getByRole("list", { name: "Etapas del proceso" });
    const stages = within(list).getAllByRole("listitem");
    expect(stages).toHaveLength(7);
    const current = stages.find((s) => s.getAttribute("aria-current") === "step");
    expect(current).toHaveTextContent("ICSARA y Adenda");
    expect(current).toHaveTextContent("10 jun 2023");
    expect(current).toHaveTextContent("Participación abierta hasta 17 ene");
    expect(stages[2]).toHaveTextContent("2 abr 2023");
  });

  it("stops a withdrawn case on its stage with the reason", () => {
    render(
      <ProcessRibbon
        state="withdrawn"
        history={[step(4, { event: "withdraw", from_state: "admitted", to_state: "withdrawn" })]}
      />
    );
    const stopped = screen
      .getAllByRole("listitem")
      .find((s) => s.getAttribute("aria-current") === "step");
    expect(stopped).toHaveTextContent("Evaluación");
    expect(stopped).toHaveTextContent("Terminó aquí: El titular desistió");
  });
});

describe("the project card", () => {
  it("shows the project's name, titular, instrument, place, documents and a way to the map", () => {
    render(<ProjectCard project={aProject()} history={[]} expedienteName={null} documents={3} />);
    expect(screen.getByRole("heading", { name: "Kimal – Lo Aguirre" })).toBeInTheDocument();
    expect(screen.getByText("Transelec S.A.")).toBeInTheDocument();
    expect(screen.getByText("EIA")).toBeInTheDocument();
    expect(screen.getByText("Lo Barnechea, Colina")).toBeInTheDocument();
    expect(screen.getByText("Metropolitana de Santiago")).toBeInTheDocument();
    expect(screen.getByText("3 documentos")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver en el mapa" })).toHaveAttribute(
      "href",
      "?screen=mapa"
    );
  });

  it("says one document in the singular and leaves out what it does not know", () => {
    render(
      <ProjectCard
        project={aProject({ expedientes: [], comunas: [], regions: [] })}
        history={[]}
        expedienteName={null}
        documents={1}
      />
    );
    expect(screen.getByText("1 documento")).toBeInTheDocument();
    expect(screen.queryByText("Titular")).not.toBeInTheDocument();
    expect(screen.queryByText("Comunas")).not.toBeInTheDocument();
  });
});

describe("the project card's words", () => {
  it("names places in title case and hides a count of zero documents", () => {
    render(
      <ProjectCard
        project={aProject({
          regions: [{ code: 13, name: "METROPOLITANA DE SANTIAGO", roman: "XIII" }],
          comunas: [{ cut: "13121", name: "PEDRO AGUIRRE CERDA", region_code: 13 }],
        })}
        history={[]}
        expedienteName={null}
        documents={0}
      />
    );
    expect(screen.getByText("Metropolitana de Santiago")).toBeInTheDocument();
    expect(screen.getByText("Pedro Aguirre Cerda")).toBeInTheDocument();
    expect(screen.queryByText(/documento/)).not.toBeInTheDocument();
  });
});

describe("the case timeline", () => {
  const words = {
    describe: (row: { event: string | null }) =>
      row.event === "issue_icsara" ? "El SEA pidió aclaraciones" : "El SEA acogió a trámite",
    actorLabel: (actor: string) => (actor === "sea" ? "SEA" : actor),
  };

  it("groups the steps by stage, newest first, each with the role's words, date and legal source", () => {
    render(
      <CaseTimeline
        history={[
          assumption("simulación desde el paso 3 del expediente real #7"),
          step(2, {
            from_state: "filed",
            to_state: "admitted",
            occurred_at: "2023-04-02T15:00:00Z",
          }),
          step(3, {
            event: "issue_icsara",
            from_state: "admitted",
            to_state: "awaiting_adenda",
            legal_source: "RSEIA arts. 38, 50",
            occurred_at: "2023-06-10T15:00:00Z",
          }),
        ]}
        {...words}
      />
    );
    const headings = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(headings).toEqual(["ICSARA y Adenda", "Evaluación", "Ingreso"]);
    const icsara = screen.getByRole("list", { name: "ICSARA y Adenda" });
    expect(icsara).toHaveTextContent("El SEA pidió aclaraciones");
    expect(icsara).toHaveTextContent("10 jun 2023");
    expect(icsara).toHaveTextContent("RSEIA arts. 38, 50");
    expect(icsara).toHaveTextContent("SEA");
    expect(screen.getByRole("list", { name: "Ingreso" })).toHaveTextContent(
      "Punto de partida de la simulación"
    );
  });

  it("folds a long stage behind 'Ver los N pasos'", () => {
    const many = Array.from({ length: 8 }, (_, i) =>
      step(i + 2, { from_state: "admitted", to_state: "admitted" })
    );
    render(<CaseTimeline history={many} {...words} collapseAfter={5} />);
    expect(
      within(screen.getByRole("list", { name: "Evaluación" })).getAllByRole("listitem")
    ).toHaveLength(5);
    fireEvent.click(screen.getByRole("button", { name: "Ver los 8 pasos" }));
    expect(
      within(screen.getByRole("list", { name: "Evaluación" })).getAllByRole("listitem")
    ).toHaveLength(8);
  });

  it("says so when there is no history", () => {
    render(<CaseTimeline history={[]} {...words} />);
    expect(screen.getByText("El caso aún no tiene pasos registrados")).toBeInTheDocument();
  });
});
