import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Project } from "@/map/project";

import { ProjectSearch } from "./ProjectSearch";

function makeProject(overrides: Partial<Project> & { id: number; name: string }): Project {
  return {
    position: [-70.65, -33.45],
    instrument: "DIA",
    status: "aprobado",
    comuna: "Santiago",
    sector: "Energía",
    year: 2022,
    seiaId: 2100000000 + overrides.id,
    ...overrides,
  };
}

const SAMPLE: Project[] = [
  makeProject({ id: 1, name: "Parque Solar Norte", comuna: "Antofagasta", seiaId: 2160211381 }),
  makeProject({ id: 2, name: "Línea Eléctrica Biobío", comuna: "Concepción", seiaId: 2154998120 }),
  makeProject({ id: 3, name: "Centro Logístico Ñuñoa", comuna: "Ñuñoa", seiaId: 2149001234 }),
  makeProject({ id: 4, name: "Planta Desaladora Atacama", comuna: "Caldera", seiaId: null }),
];

describe("ProjectSearch", () => {
  it("renders a focusable combobox input with a clear placeholder and closed listbox", () => {
    render(<ProjectSearch projects={SAMPLE} onSelect={vi.fn()} />);

    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });
    expect(input).toHaveAttribute(
      "placeholder",
      "Buscar proyecto por nombre, expediente o comuna…"
    );
    expect(input).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    input.focus();
    expect(input).toHaveFocus();
  });

  it("filters locally by name, expediente or comuna and displays all three per row", () => {
    render(<ProjectSearch projects={SAMPLE} onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "Solar" } });
    expect(input).toHaveAttribute("aria-expanded", "true");
    const solarOption = screen.getByRole("option", { name: /Parque Solar Norte/ });
    expect(solarOption).toHaveTextContent("Parque Solar Norte");
    expect(solarOption).toHaveTextContent("2160211381");
    expect(solarOption).toHaveTextContent("Antofagasta");
    expect(screen.getAllByRole("option")).toHaveLength(1);

    fireEvent.change(input, { target: { value: "2154998120" } });
    expect(screen.getByRole("option", { name: /Línea Eléctrica Biobío/ })).toHaveTextContent(
      "Concepción"
    );

    fireEvent.change(input, { target: { value: "Caldera" } });
    expect(screen.getByRole("option", { name: /Planta Desaladora Atacama/ })).toHaveTextContent(
      "Caldera"
    );
  });

  it("matches case- and accent-insensitively", () => {
    render(<ProjectSearch projects={SAMPLE} onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "nunoa" } });
    expect(screen.getByRole("option", { name: /Centro Logístico Ñuñoa/ })).toBeInTheDocument();

    fireEvent.change(input, { target: { value: "ELECTRICA CONCEPCION" } });
    expect(screen.getByRole("option", { name: /Línea Eléctrica Biobío/ })).toBeInTheDocument();
  });

  it("caps suggestions at 8 results", () => {
    const many = Array.from({ length: 15 }, (_, i) =>
      makeProject({ id: i + 1, name: `Proyecto Solar ${String(i + 1)}`, seiaId: 2160000000 + i })
    );
    render(<ProjectSearch projects={many} onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "Solar" } });
    expect(screen.getAllByRole("option")).toHaveLength(8);
  });

  it("navigates with ArrowDown/ArrowUp, updates aria-activedescendant, and selects on Enter", () => {
    const onSelect = vi.fn();
    render(<ProjectSearch projects={SAMPLE} onSelect={onSelect} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    // Matches Parque Solar Norte, Línea Eléctrica Biobío, Centro Logístico Ñuñoa, Planta Desaladora Atacama ("a").
    fireEvent.change(input, { target: { value: "a" } });
    const options = screen.getAllByRole("option");
    expect(options.length).toBeGreaterThanOrEqual(2);
    expect(input).toHaveAttribute("aria-activedescendant", options[0]?.id);
    expect(options[0]).toHaveAttribute("aria-selected", "true");

    fireEvent.keyDown(input, { key: "ArrowDown" });
    expect(input).toHaveAttribute("aria-activedescendant", options[1]?.id);
    expect(options[1]).toHaveAttribute("aria-selected", "true");

    fireEvent.keyDown(input, { key: "ArrowUp" });
    expect(input).toHaveAttribute("aria-activedescendant", options[0]?.id);

    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith(SAMPLE[1]);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(input).toHaveAttribute("aria-expanded", "false");
  });

  it("selects a suggestion on mouse click even when the click blurs the input", () => {
    const onSelect = vi.fn();
    render(<ProjectSearch projects={SAMPLE} onSelect={onSelect} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "biobio" } });
    const option = screen.getByRole("option", { name: /Línea Eléctrica Biobío/ });
    expect(option.closest("label")).toBeNull();

    fireEvent.mouseDown(option);
    fireEvent.blur(input, { relatedTarget: null });
    fireEvent.click(option);

    expect(onSelect).toHaveBeenCalledWith(SAMPLE[1]);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("closes the listbox and clears the input on Escape without selecting", () => {
    const onSelect = vi.fn();
    render(<ProjectSearch projects={SAMPLE} onSelect={onSelect} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "Solar" } });
    expect(screen.getByRole("listbox")).toBeInTheDocument();

    fireEvent.keyDown(input, { key: "Escape" });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(input).toHaveValue("");
    expect(input).toHaveAttribute("aria-expanded", "false");
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("closes the listbox on mousedown outside without selecting", () => {
    const onSelect = vi.fn();
    render(<ProjectSearch projects={SAMPLE} onSelect={onSelect} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "Solar" } });
    expect(screen.getByRole("listbox")).toBeInTheDocument();

    fireEvent.mouseDown(document.body);

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("reports empty matches and loading distinctly", () => {
    const { rerender } = render(<ProjectSearch projects={[]} loading onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "Solar" } });
    expect(screen.getByRole("status")).toHaveTextContent(/Cargando proyectos/);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    rerender(<ProjectSearch projects={SAMPLE} loading={false} onSelect={vi.fn()} />);
    fireEvent.change(input, { target: { value: "inexistente-xyz" } });
    expect(screen.getByRole("status")).toHaveTextContent(/Sin resultados/);
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("clears query and returns focus when clicking the clear button", () => {
    render(<ProjectSearch projects={SAMPLE} onSelect={vi.fn()} />);
    const input = screen.getByRole("combobox", { name: "Buscar proyecto" });

    fireEvent.change(input, { target: { value: "Solar" } });
    fireEvent.click(screen.getByRole("button", { name: "Limpiar búsqueda" }));

    expect(input).toHaveValue("");
    expect(input).toHaveFocus();
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });
});
