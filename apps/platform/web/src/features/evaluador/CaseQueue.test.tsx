import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CaseQueue } from "./CaseQueue";
import { QUEUE } from "./fixtures";

const cells = () =>
  within(screen.getByRole("table", { name: "Casos que esperan tu decisión" }))
    .getAllByRole("row")
    .slice(1)
    .map((row) =>
      within(row)
        .getAllByRole("cell")
        .map((cell) => cell.textContent)
    );

describe("CaseQueue", () => {
  it("lists the cases nearest deadline first, then those with none by their last step", () => {
    render(<CaseQueue cases={QUEUE} onOpen={vi.fn()} />);

    expect(cells().map((row) => [row[0], row[3]])).toEqual([
      ["Proyecto vencido", "Vencido hace 1 d.h."],
      ["Proyecto urgente", "2 d.h."],
      ["Proyecto lejano", "30 d.h."],
      ["Sin plazo, reciente", ""],
      ["Sin plazo, antiguoimportado", ""],
    ]);
    expect(cells()[0]?.[1]).toBe("Admitido a trámite");
    // Only the case loaded from e-SEIA carries the badge (its cell reads name + badge).
    expect(screen.getAllByText("importado")).toHaveLength(1);
  });

  it("opens a case from its row", () => {
    const onOpen = vi.fn();
    render(<CaseQueue cases={QUEUE} onOpen={onOpen} />);

    fireEvent.click(screen.getByText("Proyecto urgente"));
    expect(onOpen).toHaveBeenCalledWith(3);
  });

  it("says when nothing waits on me, instead of an empty table", () => {
    render(<CaseQueue cases={[]} onOpen={vi.fn()} />);

    expect(screen.getByText("No hay casos esperando tu revisión")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
