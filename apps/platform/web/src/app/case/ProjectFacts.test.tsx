import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ProjectFacts } from "./ProjectFacts";
import { kimalProject } from "./testFixtures";

describe("the project facts block", () => {
  it("says what the project is, where it passes and where its commitments are", () => {
    render(<ProjectFacts project={kimalProject()} history={[]} expedienteName={null} rca />);
    expect(screen.getByRole("heading", { level: 3, name: "¿Qué es?" })).toBeInTheDocument();
    expect(screen.getByText("Líneas de transmisión eléctrica de alto voltaje")).toBeInTheDocument();
    expect(screen.getByText("Titular: Conexión Kimal Lo Aguirre S.A")).toBeInTheDocument();
    expect(screen.getByText("Inversión: US$ 1.480 millones")).toBeInTheDocument();
    expect(screen.getByText("5 regiones · 35 comunas")).toBeInTheDocument();
    expect(screen.getByText("Ver las 35 comunas")).toBeInTheDocument();
    expect(
      screen.getByText(/Está en la Resolución de Calificación Ambiental \(RCA\) del expediente/)
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver fuente" })).toHaveAttribute(
      "href",
      "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2160211381"
    );
  });

  it("shows no RCA card without the expediente's address", () => {
    const project = kimalProject();
    const [kimal] = project.expedientes;
    render(
      <ProjectFacts
        project={{ ...project, expedientes: kimal === undefined ? [] : [{ ...kimal, url: null }] }}
        history={[]}
        expedienteName={null}
        rca
      />
    );
    expect(screen.queryByText(/Resolución de Calificación Ambiental/)).not.toBeInTheDocument();
  });
});
