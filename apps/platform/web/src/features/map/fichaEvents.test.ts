import { describe, expect, it } from "vitest";

import type { Expediente, ExpedienteFicha } from "@/api/client";

import { inventoryEvents, packEvents } from "./fichaEvents";

/** The smallest honest pack: the shape expediente 2161802015's artifact has. */
function pack(hitos: Record<string, number>, dates: Record<number, string | null>): Expediente {
  return {
    id: "2161802015",
    source: "test",
    captured: "2026-12-05",
    actuaciones: Object.entries(dates).map(([row, date]) => ({
      row: Number(row),
      doc_type: "Documento",
      date,
      folio: null,
      numero_oficial: null,
      emisor_kind: "sea",
      agency: null,
      hito: null,
    })),
    hitos,
    problems: [],
    coverage: { rows: 0, rows_with_date: 0, senders_unclassified: 0, level: "full", missing: [] },
    problems_coverage: { mined_rows: [], not_mined_rows: [], level: "full", note: "" },
  };
}

function listing(overrides: Partial<ExpedienteFicha["expediente"]> = {}) {
  return {
    seia_id: 999,
    name: "Proyecto",
    instrument: "DIA",
    listing_status: "Aprobado",
    filed_on: "2020-01-15",
    url: null,
    titular_name: "Titular SA",
    qualified_on: "2021-03-20",
    investment_usd: null,
    typology_letter: null,
    typology_name: null,
    region_label: null,
    location_quality: "surveyed",
    lon: -70.6,
    lat: -33.4,
    ...overrides,
  };
}

describe("packEvents", () => {
  it("turns hitos into spans, each starting at its own date and ending at the next", () => {
    const events = packEvents(
      pack(
        { presentacion: 2, admision: 3, icsara_1: 40, rca: 96 },
        { 2: "2019-07-17", 3: "2019-07-19", 40: "2019-08-29", 96: "2020-02-25" }
      )
    );

    expect(events.map((e) => e.etapa)).toEqual(["Presentación", "Admisión", "ICSARA", "RCA"]);
    expect(events[0]).toMatchObject({ start: "2019-07-17", end: "2019-07-19" });
    expect(events[2]).toMatchObject({ start: "2019-08-29", end: "2020-02-25" });
  });

  it("keeps repeated etapas as separate entries, each with its round", () => {
    const events = packEvents(
      pack(
        { presentacion: 2, icsara_1: 40, icsara_2: 89, rca: 113 },
        { 2: "2024-04-11", 40: "2024-06-03", 89: "2024-12-16", 113: "2025-04-30" }
      )
    );

    const icsaras = events.filter((e) => e.etapa === "ICSARA");
    expect(icsaras).toHaveLength(2);
    expect(icsaras[0]).toMatchObject({ round: 1, start: "2024-06-03", end: "2024-12-16" });
    expect(icsaras[1]).toMatchObject({ round: 2, start: "2024-12-16", end: "2025-04-30" });
  });

  it("closes a terminal hito on its own day", () => {
    const events = packEvents(
      pack({ presentacion: 2, rca: 96 }, { 2: "2019-07-17", 96: "2020-02-25" })
    );

    const rca = events[events.length - 1];
    expect(rca).toMatchObject({ etapa: "RCA", start: "2020-02-25", end: "2020-02-25" });
    expect(rca?.open).not.toBe(true);
  });

  it("never invents the end of a non-terminal last hito: it is unknown, not en curso", () => {
    const events = packEvents(
      pack({ presentacion: 2, icsara_1: 35 }, { 2: "2021-07-19", 35: "2021-09-03" })
    );

    const last = events[events.length - 1];
    expect(last?.end).toBeNull();
    expect(last?.open).not.toBe(true);
  });

  it("shows sin dato for a hito whose actuación carries no date", () => {
    const events = packEvents(pack({ presentacion: 2, admision: 3 }, { 2: "2019-07-17", 3: null }));

    expect(events[1]).toMatchObject({ etapa: "Admisión", start: null });
    expect(events[0]?.end).toBeNull();
  });
});

describe("inventoryEvents", () => {
  it("shows the two dates the inventory carries and nothing more", () => {
    const [event] = inventoryEvents(listing());

    expect(event).toMatchObject({
      start: "2020-01-15",
      end: "2021-03-20",
    });
    expect(event?.open).not.toBe(true);
  });

  it("marks the span en curso while the expediente is in calificación with no decision yet", () => {
    const [event] = inventoryEvents(
      listing({ listing_status: "En Calificación", qualified_on: null })
    );

    expect(event?.open).toBe(true);
  });

  it("never guesses a calificación date for a decided project that lacks one", () => {
    const [event] = inventoryEvents(listing({ qualified_on: null }));

    expect(event?.end).toBeNull();
    expect(event?.open).not.toBe(true);
  });

  it("shows sin dato when the inventory carries no presentation date either", () => {
    const [event] = inventoryEvents(listing({ filed_on: null, qualified_on: null }));

    expect(event?.start).toBeNull();
    expect(event?.end).toBeNull();
  });
});
