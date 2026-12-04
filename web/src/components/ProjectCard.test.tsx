import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProjectCard } from "@/components/ProjectCard";
import { generateProjects } from "@/map/seed";

const project = generateProjects(5, 7)[0]!;
const noop = () => undefined;

describe("ProjectCard", () => {
  it("shows a hint when nothing is selected", () => {
    render(<ProjectCard selection={{ kind: "none" }} onClose={noop} />);
    expect(screen.getByText("Selecciona un proyecto en el mapa.")).toBeInTheDocument();
  });

  it("renders a project's name, comuna, status, sector and year", () => {
    render(<ProjectCard selection={{ kind: "project", project }} onClose={noop} />);
    expect(screen.getByRole("heading", { name: project.name })).toBeInTheDocument();
    expect(screen.getByText(project.comuna)).toBeInTheDocument();
    expect(screen.getByText(project.status)).toBeInTheDocument();
    expect(screen.getByText(project.sector)).toBeInTheDocument();
    expect(screen.getByText(project.presentation)).toBeInTheDocument();
    expect(screen.getByText(String(project.year))).toBeInTheDocument();
  });

  it("calls onClose from the close button", () => {
    const onClose = vi.fn();
    render(<ProjectCard selection={{ kind: "project", project }} onClose={onClose} />);
    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders a cluster with its count and a sample of projects", () => {
    const projects = generateProjects(3, 21);
    render(<ProjectCard selection={{ kind: "cluster", count: 9, projects }} onClose={noop} />);
    expect(screen.getByRole("heading", { name: "9 proyectos en la zona" })).toBeInTheDocument();
    for (const p of projects) {
      expect(screen.getByText(new RegExp(p.name))).toBeInTheDocument();
    }
    expect(screen.getByText("…y 6 más")).toBeInTheDocument();
  });

  it("renders a cluster that reports a count without points", () => {
    render(<ProjectCard selection={{ kind: "cluster", count: 4, projects: [] }} onClose={noop} />);
    expect(screen.getByRole("heading", { name: "4 proyectos en la zona" })).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});
