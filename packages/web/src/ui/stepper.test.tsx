// The ordered stages of a process: what is done, where it stands, where it stopped.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Stepper, type Step } from ".";

const STAGES: Step[] = [
  { id: "ingreso", label: "Ingreso", status: "done", date: "3 mar 2023" },
  { id: "admision", label: "Admisión", status: "done", date: "10 mar 2023" },
  {
    id: "evaluacion",
    label: "Evaluación",
    status: "current",
    date: "20 mar 2023",
    sublabel: "Participación abierta hasta 17 ene",
  },
  { id: "rca", label: "Calificación (RCA)", status: "upcoming" },
];

describe("Stepper", () => {
  it("lists every stage in order, marks the current one and says each status in words", () => {
    render(<Stepper label="Etapas del proceso" steps={STAGES} />);
    const list = screen.getByRole("list", { name: "Etapas del proceso" });
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(4);
    expect(items[0]).toHaveTextContent("Ingreso");
    expect(items[0]).toHaveTextContent("completada");
    expect(items[0]).toHaveTextContent("3 mar 2023");
    expect(items[2]).toHaveAttribute("aria-current", "step");
    expect(items[2]).toHaveTextContent("etapa actual");
    expect(items[2]).toHaveTextContent("Participación abierta hasta 17 ene");
    expect(items[3]).toHaveTextContent("pendiente");
    expect(items[3]).toHaveAttribute("data-status", "upcoming");
  });

  it("carries the compact line the narrow layout shows: Etapa N de M · label", () => {
    render(<Stepper label="Etapas" steps={STAGES} />);
    expect(screen.getByText("Etapa 3 de 4 · Evaluación")).toBeInTheDocument();
  });

  it("marks a stopped stage as where the process ended and points the compact line at it", () => {
    const steps: Step[] = [
      { id: "a", label: "Ingreso", status: "done" },
      { id: "b", label: "Admisión", status: "stopped", sublabel: "Terminó aquí: desistió" },
      { id: "c", label: "Evaluación", status: "upcoming" },
    ];
    render(<Stepper label="Etapas" steps={steps} />);
    const items = screen.getAllByRole("listitem");
    expect(items[1]).toHaveAttribute("aria-current", "step");
    expect(items[1]).toHaveTextContent("terminó aquí");
    expect(screen.getByText("Etapa 2 de 3 · Admisión")).toBeInTheDocument();
  });

  it("says the process finished when every stage is done", () => {
    const steps: Step[] = [
      { id: "a", label: "Ingreso", status: "done" },
      { id: "b", label: "Calificación", status: "done" },
    ];
    render(<Stepper label="Etapas" steps={steps} />);
    expect(screen.getByText("Etapa 2 de 2 · Calificación")).toBeInTheDocument();
  });

  it("makes each stage a button when it can be picked, and reports the pick", () => {
    const onSelect = vi.fn();
    render(<Stepper label="Etapas" steps={STAGES} onSelect={onSelect} />);
    fireEvent.click(screen.getByRole("button", { name: /Admisión/ }));
    expect(onSelect).toHaveBeenCalledWith("admision");
  });

  it("renders no buttons when stages are only shown", () => {
    render(<Stepper label="Etapas" steps={STAGES} />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});
