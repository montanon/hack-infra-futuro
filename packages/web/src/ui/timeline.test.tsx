import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Timeline, type TimelineEvent } from ".";

// The real seed expediente (HIF-26): Parque Terra Energía Renovable, e-SEIA 2147933035.
// The file is tracked in the repo (docs/data/seia-seed.md); the test reads it so the
// "complete with real data" criterion is proven against what the SEA actually published,
// never against a hand-copied fixture that could drift.
const SEED_TIMELINE = path.join(
  import.meta.dirname,
  "../../../../data/seed/seia/expedientes/expediente_2147933035_timeline.json"
);

interface SeedRow {
  evento: string;
  fecha: string;
}

// The document-level events that mark an etapa, with the label a citizen reads.
const HITO_LABELS: Record<string, string> = {
  presentacion_eia: "Presentación",
  admision: "Admisión",
  pac: "PAC",
  icsara: "ICSARA",
  adenda: "Adenda",
  adenda_complementaria: "Adenda complementaria",
  ice: "ICE",
  rca: "RCA",
};

/**
 * One hito occurrence becomes one event that spans to the next hito; the terminal one (the
 * RCA) is a milestone that starts and ends on its own day. Etapas the expediente repeats
 * (PAC, ICSARA, adendas) carry their round, first one first.
 */
function seedEvents(rows: SeedRow[]): TimelineEvent[] {
  const hitos = rows
    .filter((row) => row.evento in HITO_LABELS)
    .map((row) => ({ evento: row.evento, date: row.fecha.slice(0, 10) }))
    .sort((a, b) => (a.date < b.date ? -1 : 1));
  const totals = new Map<string, number>();
  for (const hito of hitos) totals.set(hito.evento, (totals.get(hito.evento) ?? 0) + 1);
  const seen = new Map<string, number>();
  return hitos.map((hito, index) => {
    const round = (seen.get(hito.evento) ?? 0) + 1;
    seen.set(hito.evento, round);
    const next = hitos[index + 1];
    return {
      etapa: HITO_LABELS[hito.evento] ?? hito.evento,
      start: hito.date,
      end: next === undefined ? hito.date : next.date,
      round: (totals.get(hito.evento) ?? 0) > 1 ? round : null,
    };
  });
}

function entries() {
  return screen.getByRole("list", { name: "Línea de tiempo" }).querySelectorAll("li");
}

describe("Timeline", () => {
  it("draws each etapa with its dates and its days", () => {
    render(
      <Timeline
        events={[
          { etapa: "Admisión", start: "2020-08-12", end: "2020-08-18" },
          { etapa: "Evaluación", start: "2020-08-18", end: "2021-02-17" },
        ]}
      />
    );

    const items = entries();
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("Admisión");
    expect(items[0]).toHaveTextContent("2020-08-12");
    expect(items[0]).toHaveTextContent("2020-08-18");
    expect(items[0]).toHaveTextContent("6 días");
    expect(items[1]).toHaveTextContent("183 días");
  });

  it("draws repeated etapas as separate entries, each with its round", () => {
    render(
      <Timeline
        events={[
          { etapa: "ICSARA", start: "2021-02-17", end: "2022-02-16", round: 1 },
          { etapa: "ICSARA", start: "2022-03-31", end: "2022-11-16", round: 2 },
        ]}
      />
    );

    const items = entries();
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("ronda 1");
    expect(items[0]).toHaveTextContent("364 días");
    expect(items[1]).toHaveTextContent("ronda 2");
    expect(items[1]).toHaveTextContent("230 días");
  });

  it("marks an open etapa as en curso and counts its days up to today", () => {
    render(
      <Timeline
        today="2021-01-15"
        events={[{ etapa: "Evaluación", start: "2020-08-18", end: null, open: true }]}
      />
    );

    const item = entries()[0];
    expect(item).toHaveTextContent("en curso");
    // 2020-08-18 → 2021-01-15 is 150 days.
    expect(item).toHaveTextContent("150 días");
    expect(item).not.toHaveTextContent("sin dato");
  });

  it("shows sin dato for unknown dates, never a 1900 or an invented one", () => {
    render(
      <Timeline
        events={[
          { etapa: "Presentación", start: null, end: null },
          { etapa: "Calificación", start: "2020-08-12", end: null },
        ]}
      />
    );

    const items = entries();
    expect(items[0]).toHaveTextContent("sin dato");
    expect(items[1]).toHaveTextContent("2020-08-12");
    expect(items[1]).toHaveTextContent("sin dato");
    expect(screen.getByRole("list", { name: "Línea de tiempo" })).not.toHaveTextContent("1900");
  });

  it("shows a named empty state for an empty list, never a bare nothing", () => {
    render(<Timeline events={[]} />);

    expect(screen.queryByRole("list")).not.toBeInTheDocument();
    expect(screen.getByText("Sin eventos en la línea de tiempo")).toBeInTheDocument();
  });

  it("renders the real seed expediente 2147933035 complete: every etapa, repeats apart", () => {
    const rows = JSON.parse(readFileSync(SEED_TIMELINE, "utf8")) as SeedRow[];
    const events = seedEvents(rows);
    render(<Timeline events={events} />);

    // Presentación, admisión, 2 PAC, 3 ICSARA, 1 adenda, 2 adendas complementarias, ICE, RCA.
    const items = entries();
    expect(items).toHaveLength(12);
    const icsaras = [...items].filter((item) => item.textContent.includes("ICSARA"));
    expect(icsaras).toHaveLength(3);
    expect(icsaras[0]).toHaveTextContent("ronda 1");
    expect(icsaras[0]).toHaveTextContent("2021-02-17");
    expect(icsaras[1]).toHaveTextContent("ronda 2");
    expect(icsaras[2]).toHaveTextContent("ronda 3");

    // Real dates, real spans: presentación 2020-08-12, admisión in 6 days, RCA 2023-05-18.
    expect(items[0]).toHaveTextContent("Presentación");
    expect(items[0]).toHaveTextContent("2020-08-12");
    expect(items[1]).toHaveTextContent("Admisión");
    expect(items[1]).toHaveTextContent("99 días");
    const rca = items[items.length - 1];
    expect(rca).toHaveTextContent("RCA");
    expect(rca).toHaveTextContent("2023-05-18");
    // Nothing open, nothing unknown: the whole expediente is accounted for.
    const list = screen.getByRole("list", { name: "Línea de tiempo" });
    expect(list).not.toHaveTextContent("sin dato");
    expect(list).not.toHaveTextContent("en curso");
  });
});
