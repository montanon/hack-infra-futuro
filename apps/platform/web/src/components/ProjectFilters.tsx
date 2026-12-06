import { useId, useState } from "react";
import type { ReactNode } from "react";

import { OUTCOMES, OUTCOME_COLORS, OUTCOME_LABELS } from "@/map/outcomes";
import type { Outcome } from "@/map/outcomes";
import type { SectorCount } from "@/map/projectFilters";

export interface ProjectFiltersProps {
  outcomes: ReadonlySet<Outcome>;
  onToggleOutcome: (outcome: Outcome) => void;
  sector: string | null;
  sectors: SectorCount[];
  onSector: (sector: string | null) => void;
  years: [number, number];
  /** The span the data actually covers, which bounds the sliders. */
  bounds: [number, number];
  onYears: (years: [number, number]) => void;
  /** Whether the year range also keeps the projects with no known filing year. */
  includeUnknownYear: boolean;
  onIncludeUnknownYear: (include: boolean) => void;
  /** How many projects in the current set have no known year, so the control is not a guess. */
  unknownYearCount: number;
  /** Rendered above the filters, inside the collapsible body (the view toggle). */
  header?: ReactNode;
  /** Rendered below the filters, inside the collapsible body (counts, data source note). */
  children?: ReactNode;
}

const COLLAPSED_KEY = "hif.mapFilters.collapsed";

function readCollapsed(): boolean {
  try {
    return window.sessionStorage.getItem(COLLAPSED_KEY) === "1";
  } catch {
    return false;
  }
}

function writeCollapsed(collapsed: boolean): void {
  try {
    window.sessionStorage.setItem(COLLAPSED_KEY, collapsed ? "1" : "0");
  } catch {
    // Storage can be unavailable (private mode); the panel still works for this visit.
  }
}

function swatch(outcome: Outcome): string {
  return `rgb(${OUTCOME_COLORS[outcome].join(",")})`;
}

/**
 * The controls that cut the project set down: outcome, sector and a year range. Split out of
 * `ProjectOverlay` so neither file carries both the deck.gl wiring and the form.
 */
export function ProjectFilters({
  outcomes,
  onToggleOutcome,
  sector,
  sectors,
  onSector,
  years,
  bounds,
  onYears,
  includeUnknownYear,
  onIncludeUnknownYear,
  unknownYearCount,
  header,
  children,
}: ProjectFiltersProps) {
  const bodyId = useId();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [from, to] = years;
  const [min, max] = bounds;

  const label = collapsed ? "Mostrar filtros" : "Ocultar filtros";

  return (
    <>
      <button
        type="button"
        className="filters-toggle"
        aria-label={label}
        aria-expanded={!collapsed}
        aria-controls={bodyId}
        onClick={() => {
          const next = !collapsed;
          setCollapsed(next);
          writeCollapsed(next);
        }}
      >
        <span aria-hidden="true">{collapsed ? "▸ " : "▾ "}</span>
        {label}
      </button>
      {/* Hidden, not unmounted, so nothing the body holds is lost on collapse. */}
      <div id={bodyId} hidden={collapsed} className="filters-body">
        {header}
        <div className="project-filters">
          <fieldset className="outcome-filter">
            <legend>Resultado</legend>
            {OUTCOMES.map((outcome) => (
              <label key={outcome}>
                <input
                  type="checkbox"
                  checked={outcomes.has(outcome)}
                  onChange={() => {
                    onToggleOutcome(outcome);
                  }}
                />
                <span className="outcome-swatch" style={{ backgroundColor: swatch(outcome) }} />
                {OUTCOME_LABELS[outcome]}
              </label>
            ))}
          </fieldset>

          <label className="sector-filter">
            Tipología
            <select
              value={sector ?? ""}
              onChange={(event) => {
                onSector(event.target.value === "" ? null : event.target.value);
              }}
            >
              <option value="">Todas</option>
              {sectors.map(({ sector: name, count }) => (
                // e-SEIA's typologies run to a paragraph; the full text stays in the tooltip.
                <option key={name} value={name} title={name}>
                  {`${name.slice(0, 60)}${name.length > 60 ? "…" : ""} (${String(count)})`}
                </option>
              ))}
            </select>
          </label>

          <label className="year-filter">
            {`Desde ${String(from)}`}
            <input
              type="range"
              min={min}
              max={max}
              step={1}
              value={from}
              onChange={(event) => {
                // Clamped: the ends never cross, so the range never empties the map (J-26).
                onYears([Math.min(Number(event.target.value), to), to]);
              }}
            />
          </label>
          <label className="year-filter">
            {`Hasta ${String(to)}`}
            <input
              type="range"
              min={min}
              max={max}
              step={1}
              value={to}
              onChange={(event) => {
                onYears([from, Math.max(Number(event.target.value), from)]);
              }}
            />
          </label>
          {unknownYearCount > 0 && (
            <label className="unknown-year-filter">
              <input
                type="checkbox"
                checked={includeUnknownYear}
                onChange={(event) => {
                  onIncludeUnknownYear(event.target.checked);
                }}
              />
              {`Incluir ${String(unknownYearCount)} proyectos sin año conocido`}
            </label>
          )}
        </div>
        {children}
      </div>
    </>
  );
}
