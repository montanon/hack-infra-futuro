import { renderWithQuery } from "@hif/web/testing";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CaseFrame, LoadedCaseFrame } from "./CaseFrame";
import type { CaseFrameLoaders } from "./data";
import { aCase, aProject, aWindow, assumption, step } from "./testFixtures";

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
    expect(await screen.findByText("0 documentos")).toBeInTheDocument();
    expect(screen.getByText(/cierra el 17 de enero de 2027/)).toBeInTheDocument();
    expect(api.getProject).toHaveBeenCalledWith(9);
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
