import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProjectCard } from "@/components/ProjectCard";
import type { Project } from "@/map/dataset";

function project(partial: Partial<Project> = {}): Project {
  return {
    id: 1,
    name: "Parque Fotovoltaico Atacama",
    comuna: "Calama",
    position: [-68.9, -22.4],
    status: "aprobado",
    sector: "Energía",
    instrument: "DIA",
    year: 2020,
    locationUnvalidated: false,
    ...partial,
  };
}

const noop = () => undefined;

describe("ProjectCard", () => {
  it("shows a hint when nothing is selected", () => {
    render(<ProjectCard selection={{ kind: "none" }} onClose={noop} />);
    expect(
      screen.getByText(/Selecciona un proyecto en el mapa para ver su ficha/)
    ).toBeInTheDocument();
  });

  it("renders a project's name, comuna, status, sector, instrument and year", () => {
    const p = project();
    render(<ProjectCard selection={{ kind: "project", project: p }} onClose={noop} />);
    expect(screen.getByRole("heading", { name: p.name })).toBeInTheDocument();
    expect(screen.getByText(p.comuna!)).toBeInTheDocument();
    expect(screen.getByText("Aprobados")).toBeInTheDocument();
    expect(screen.getByText(p.sector!)).toBeInTheDocument();
    expect(screen.getByText(p.instrument!)).toBeInTheDocument();
    expect(screen.getByText(String(p.year))).toBeInTheDocument();
  });

  it("says so, instead of inventing a value, for a project missing comuna, sector, instrument or year", () => {
    const p = project({ comuna: null, sector: null, year: null, instrument: null });
    render(<ProjectCard selection={{ kind: "project", project: p }} onClose={noop} />);
    expect(screen.getAllByText("Sin información").length).toBeGreaterThanOrEqual(4);
  });

  it("says when the project's location was never validated by the SEA (HIF-167)", () => {
    const p = project({ locationUnvalidated: true });
    render(<ProjectCard selection={{ kind: "project", project: p }} onClose={noop} />);
    expect(screen.getByText(/ubicación declarada no validada por el SEA/i)).toBeInTheDocument();
  });

  it("makes no validation caveat for a validated project", () => {
    render(<ProjectCard selection={{ kind: "project", project: project() }} onClose={noop} />);
    expect(screen.queryByText(/no validada por el SEA/i)).not.toBeInTheDocument();
  });

  it("calls onClose from the close button", () => {
    const onClose = vi.fn();
    const p = project();
    render(<ProjectCard selection={{ kind: "project", project: p }} onClose={onClose} />);
    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders a cluster with its count and a sample of projects", () => {
    const projects = [
      project({ id: 1, name: "Proyecto Uno" }),
      project({ id: 2, name: "Proyecto Dos" }),
      project({ id: 3, name: "Proyecto Tres" }),
    ];
    render(<ProjectCard selection={{ kind: "cluster", count: 9, projects }} onClose={noop} />);
    expect(screen.getByRole("heading", { name: "9 proyectos en la zona" })).toBeInTheDocument();
    for (const p of projects) {
      expect(screen.getByText(new RegExp(p.name))).toBeInTheDocument();
    }
    expect(screen.getByText("…y 6 más")).toBeInTheDocument();
  });

  it("breaks a cluster down by outcome, so the colour of the symbol is explained", () => {
    const projects = [
      project({ id: 1, status: "aprobado" }),
      project({ id: 2, status: "aprobado" }),
      project({ id: 3, status: "no_aprobado" }),
    ];
    render(<ProjectCard selection={{ kind: "cluster", count: 3, projects }} onClose={noop} />);

    expect(screen.getByText("Aprobados")).toBeInTheDocument();
    expect(screen.getByTestId("outcome-count-aprobado")).toHaveTextContent("2");
    expect(screen.getByTestId("outcome-count-no_aprobado")).toHaveTextContent("1");
    // An outcome nobody reached is not worth a row.
    expect(screen.queryByTestId("outcome-count-en_calificacion")).not.toBeInTheDocument();
  });

  it("renders a cluster that reports a count without points", () => {
    render(<ProjectCard selection={{ kind: "cluster", count: 4, projects: [] }} onClose={noop} />);
    expect(screen.getByRole("heading", { name: "4 proyectos en la zona" })).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});
