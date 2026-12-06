import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { DemoCasePicker } from "./DemoCasePicker";

const CASES = [
  { id: 1, project: "Réplica", state: "rca_favourable", simulation: false },
  { id: 9, project: "Demo", state: "admitted", simulation: true },
];

describe("DemoCasePicker", () => {
  it("puts simulations first, badged, and marks the open case", () => {
    render(<DemoCasePicker cases={CASES} current={9} onPick={vi.fn()} />);

    const buttons = within(
      screen.getByRole("group", { name: "Casos de demostración" })
    ).getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual([
      "Demo · Admitido a trámitesimulación",
      "Réplica · RCA favorable",
    ]);
    expect(buttons[0]).toHaveAttribute("aria-pressed", "true");
  });

  it("opens the case picked", () => {
    const onPick = vi.fn();
    render(<DemoCasePicker cases={CASES} current={null} onPick={onPick} />);

    fireEvent.click(screen.getByRole("button", { name: /Réplica/ }));
    expect(onPick).toHaveBeenCalledWith(1);
  });

  it("says when no demo case is loaded", () => {
    render(<DemoCasePicker cases={[]} current={null} onPick={vi.fn()} />);

    expect(screen.getByText("No hay casos de demostración cargados")).toBeInTheDocument();
  });
});
