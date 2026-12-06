import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CaseQueue } from "./CaseQueue";
import { QUEUE } from "./fixtures";

const firstCells = () =>
  within(screen.getByRole("table", { name: "Casos que esperan tu decisión" }))
    .getAllByRole("row")
    .slice(1)
    .map((row) =>
      within(row)
        .getAllByRole("cell")
        .map((cell) => cell.textContent)
    );

describe("CaseQueue", () => {
  it("lists the cases nearest deadline first, overdue on top, no deadline last", () => {
    render(<CaseQueue cases={QUEUE} onOpen={vi.fn()} />);

    expect(firstCells()).toEqual([
      ["Proyecto vencido", "Admitido a trámite", "Vencido hace 1 d.h."],
      ["Proyecto urgente", "Admitido a trámite", "2 d.h."],
      ["Proyecto lejano", "Revisión de Adenda", "30 d.h."],
      ["Proyecto sin plazo", "Ingresado", "Sin plazo"],
    ]);
  });

  it("opens a case from its row", () => {
    const onOpen = vi.fn();
    render(<CaseQueue cases={QUEUE} onOpen={onOpen} />);

    fireEvent.click(screen.getByText("Proyecto urgente"));
    expect(onOpen).toHaveBeenCalledWith(3);
  });

  it("says when nothing waits on me, instead of an empty table", () => {
    render(<CaseQueue cases={[]} onOpen={vi.fn()} />);

    expect(screen.getByText("No tienes casos pendientes")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
