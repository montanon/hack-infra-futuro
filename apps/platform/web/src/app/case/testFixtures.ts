// Shapes of the API the case page's tests build on.
import type { Case, Project } from "@/api/client";
import type { ParticipationWindow } from "@/api/participation";

import type { HistoryRow } from "./seiaStages";

export function step(seq: number, over: Partial<HistoryRow> = {}): HistoryRow {
  return {
    seq,
    kind: "step",
    event: "admit",
    actor: "sea",
    from_state: "filed",
    to_state: "admitted",
    guards: [],
    inferred: false,
    kernel_sha256: "a".repeat(64),
    legal_source: "RSEIA art. 31",
    occurred_at: "2023-04-02T15:00:00Z",
    recorded_at: "2026-12-06T12:00:00Z",
    ...over,
  };
}

export function assumption(reason: string): HistoryRow {
  return step(1, {
    kind: "assumption",
    event: null,
    actor: null,
    from_state: "to_be_filed",
    to_state: "to_be_filed",
    legal_source: reason,
    occurred_at: null,
  });
}

export function aCase(over: Partial<Case> = {}): Case {
  return {
    id: 5,
    state: "admitted",
    mode: "replay",
    version: 1,
    facts: [],
    kernel_sha256: "a".repeat(64),
    history: [],
    enabled: [],
    ...over,
  };
}

type Expediente = Project["expedientes"][number];

export function anExpediente(over: Partial<Expediente> = {}): Expediente {
  return {
    name: "Kimal – Lo Aguirre",
    seia_id: 2160211381,
    instrument: "EIA",
    titular_name: "Transelec S.A.",
    filed_on: "2023-03-20",
    qualified_on: null,
    investment_usd: null,
    lat: null,
    lon: null,
    listing_status: null,
    location_quality: "missing",
    region_label: null,
    typology_letter: null,
    typology_name: null,
    url: null,
    ...over,
  };
}

export function aProject(over: Partial<Project> = {}): Project {
  return {
    id: 9,
    name: "Kimal – Lo Aguirre",
    expedientes: [anExpediente()],
    comunas: [
      { cut: "13115", name: "Lo Barnechea", region_code: 13 },
      { cut: "13301", name: "Colina", region_code: 13 },
    ],
    regions: [{ code: 13, name: "Metropolitana de Santiago", roman: "XIII" }],
    ...over,
  };
}

export function aWindow(over: Partial<ParticipationWindow> = {}): ParticipationWindow {
  return {
    id: 1,
    kind: "pac",
    round: null,
    status: "open",
    opens_on: "2026-12-01",
    closes_on: null,
    closed_by_sea: false,
    observations: 0,
    ...over,
  };
}
