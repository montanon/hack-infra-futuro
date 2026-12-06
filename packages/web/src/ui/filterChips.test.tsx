// A row of chips that filter a list: one is on at a time, each may carry a count.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FilterChips } from ".";

const OPTIONS = [
  { id: "te-toca", label: "Te toca", count: 3 },
  { id: "seguidos", label: "Seguidos", count: 5 },
  { id: "todos", label: "Todos" },
];

describe("FilterChips", () => {
  it("is a named group of toggle buttons, with the chosen one pressed", () => {
    render(
      <FilterChips label="Filtrar casos" options={OPTIONS} value="seguidos" onChange={vi.fn()} />
    );
    const group = screen.getByRole("group", { name: "Filtrar casos" });
    const chips = within(group).getAllByRole("button");
    expect(chips).toHaveLength(3);
    expect(within(group).getByRole("button", { name: /Seguidos/ })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(within(group).getByRole("button", { name: /Te toca/ })).toHaveAttribute(
      "aria-pressed",
      "false"
    );
  });

  it("shows the count beside the label, and none when it has no count", () => {
    render(<FilterChips label="Filtrar" options={OPTIONS} value="todos" onChange={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Te toca 3" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Todos" })).toBeVisible();
  });

  it("reports the chip picked", () => {
    const onChange = vi.fn();
    render(<FilterChips label="Filtrar" options={OPTIONS} value="todos" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: /Te toca/ }));
    expect(onChange).toHaveBeenCalledWith("te-toca");
  });
});
