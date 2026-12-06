import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProjectFilters } from "@/components/ProjectFilters";
import type { ProjectFiltersProps } from "@/components/ProjectFilters";
import { OUTCOME_LABELS } from "@/map/outcomes";
import { ALL_OUTCOMES_FILTER } from "@/map/projectFilters";

function props(partial: Partial<ProjectFiltersProps> = {}): ProjectFiltersProps {
  return {
    outcomes: ALL_OUTCOMES_FILTER,
    onToggleOutcome: vi.fn(),
    sector: null,
    sectors: [
      { sector: "Centrales generadoras de energía mayores a 3 MW", count: 2497 },
      { sector: "Proyectos inmobiliarios", count: 2155 },
    ],
    onSector: vi.fn(),
    years: [2000, 2026],
    bounds: [1992, 2026],
    onYears: vi.fn(),
    includeUnknownYear: true,
    onIncludeUnknownYear: vi.fn(),
    unknownYearCount: 11_438,
    ...partial,
  };
}

describe("ProjectFilters — outcome", () => {
  it("offers every outcome, checked, so nothing is hidden by default", () => {
    render(<ProjectFilters {...props()} />);
    for (const label of Object.values(OUTCOME_LABELS)) {
      expect(screen.getByRole("checkbox", { name: label })).toBeChecked();
    }
  });

  it("reports the outcome the reader switched off", () => {
    const onToggleOutcome = vi.fn();
    render(<ProjectFilters {...props({ onToggleOutcome })} />);

    fireEvent.click(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado }));

    expect(onToggleOutcome).toHaveBeenCalledWith("aprobado");
  });

  it("shows an outcome as unchecked when it is not in the filter", () => {
    render(<ProjectFilters {...props({ outcomes: new Set(["no_aprobado"]) })} />);
    expect(screen.getByRole("checkbox", { name: OUTCOME_LABELS.no_aprobado })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado })).not.toBeChecked();
  });

  it("never offers 'Rechazados' as a label for the not-approved bucket", () => {
    render(<ProjectFilters {...props()} />);
    expect(screen.queryByText(/rechazado/i)).not.toBeInTheDocument();
  });
});

describe("ProjectFilters — sector", () => {
  it("lists the sectors present, with how many projects each holds", () => {
    render(<ProjectFilters {...props()} />);

    const select = screen.getByRole("combobox", { name: /tipolog/i });

    expect(select).toHaveValue("");
    expect(
      screen.getByRole("option", { name: /Proyectos inmobiliarios \(2155\)/ })
    ).toBeInTheDocument();
  });

  it("reports the chosen sector, and a return to all of them", () => {
    const onSector = vi.fn();
    render(<ProjectFilters {...props({ onSector })} />);
    const select = screen.getByRole("combobox", { name: /tipolog/i });

    fireEvent.change(select, { target: { value: "Proyectos inmobiliarios" } });
    expect(onSector).toHaveBeenCalledWith("Proyectos inmobiliarios");

    fireEvent.change(select, { target: { value: "" } });
    expect(onSector).toHaveBeenLastCalledWith(null);
  });
});

describe("ProjectFilters — years", () => {
  it("is a range with both ends, inside the span of the data", () => {
    render(<ProjectFilters {...props()} />);

    const from = screen.getByRole("slider", { name: /desde/i });
    const to = screen.getByRole("slider", { name: /hasta/i });

    expect(from).toHaveValue("2000");
    expect(to).toHaveValue("2026");
    expect(from).toHaveAttribute("min", "1992");
    expect(to).toHaveAttribute("max", "2026");
  });

  it("reports a new lower end without losing the upper one", () => {
    const onYears = vi.fn();
    render(<ProjectFilters {...props({ onYears })} />);

    fireEvent.change(screen.getByRole("slider", { name: /desde/i }), {
      target: { value: "2010" },
    });

    expect(onYears).toHaveBeenCalledWith([2010, 2026]);
  });

  it("reports a new upper end without losing the lower one", () => {
    const onYears = vi.fn();
    render(<ProjectFilters {...props({ onYears })} />);

    fireEvent.change(screen.getByRole("slider", { name: /hasta/i }), { target: { value: "2015" } });

    expect(onYears).toHaveBeenCalledWith([2000, 2015]);
  });

  it("offers a visible, named control for the projects with no known year", () => {
    render(<ProjectFilters {...props({ unknownYearCount: 11_438, includeUnknownYear: true })} />);

    const toggle = screen.getByRole("checkbox", { name: /11438 proyectos sin año/i });
    expect(toggle).toBeChecked();
  });

  it("reports when the reader excludes the projects with no known year", () => {
    const onIncludeUnknownYear = vi.fn();
    render(<ProjectFilters {...props({ onIncludeUnknownYear })} />);

    fireEvent.click(screen.getByRole("checkbox", { name: /sin año conocido/i }));

    expect(onIncludeUnknownYear).toHaveBeenCalledWith(false);
  });
});

describe("ProjectFilters — collapse", () => {
  it("collapses and expands, keeping a changed filter and not calling onChange", () => {
    window.sessionStorage.clear();
    const onToggleOutcome = vi.fn();
    const { rerender } = render(<ProjectFilters {...props({ onToggleOutcome })} />);
    const toggle = screen.getByRole("button", { name: "Ocultar filtros" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Mostrar filtros" })).toHaveAttribute(
      "aria-expanded",
      "false"
    );
    expect(screen.queryByRole("checkbox", { name: OUTCOME_LABELS.aprobado })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Mostrar filtros" }));
    expect(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado })).toBeVisible();
    expect(onToggleOutcome).not.toHaveBeenCalled();

    rerender(
      <ProjectFilters {...props({ onToggleOutcome, outcomes: new Set(["no_aprobado"]) })} />
    );
    fireEvent.click(screen.getByRole("button", { name: "Ocultar filtros" }));
    fireEvent.click(screen.getByRole("button", { name: "Mostrar filtros" }));
    expect(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado })).not.toBeChecked();
  });

  it("persists the state in sessionStorage and starts collapsed when it is 1", () => {
    window.sessionStorage.clear();
    const first = render(<ProjectFilters {...props()} />);
    fireEvent.click(screen.getByRole("button", { name: "Ocultar filtros" }));
    expect(window.sessionStorage.getItem("hif.mapFilters.collapsed")).toBe("1");
    first.unmount();

    render(<ProjectFilters {...props()} />);
    expect(screen.getByRole("button", { name: "Mostrar filtros" })).toHaveAttribute(
      "aria-expanded",
      "false"
    );
    window.sessionStorage.clear();
  });
});

describe("ProjectFilters — year range (J-26)", () => {
  it("never lets 'Desde' pass 'Hasta': the range is clamped, so it cannot cross", () => {
    const onYears = vi.fn();
    render(<ProjectFilters {...props({ years: [2000, 2010], onYears })} />);

    fireEvent.change(screen.getByRole("slider", { name: /Desde/ }), { target: { value: "2020" } });

    expect(onYears).toHaveBeenLastCalledWith([2010, 2010]);
  });

  it("never lets 'Hasta' fall below 'Desde'", () => {
    const onYears = vi.fn();
    render(<ProjectFilters {...props({ years: [2000, 2010], onYears })} />);

    fireEvent.change(screen.getByRole("slider", { name: /Hasta/ }), { target: { value: "1995" } });

    expect(onYears).toHaveBeenLastCalledWith([2000, 2000]);
  });

  it("offers no unknown-year checkbox when every project has a year", () => {
    render(<ProjectFilters {...props({ unknownYearCount: 0 })} />);
    expect(screen.queryByRole("checkbox", { name: /sin año conocido/i })).not.toBeInTheDocument();
  });
});
