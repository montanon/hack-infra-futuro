// Fixtures mirroring the real similares contract (packages/similares), shaped like expediente
// 2161802015 but smaller. Field names match the generated API types exactly.
import type { CatalogEntry, Citation, SimilaresResult } from "@/api/client";

export const citationR1: Citation = {
  expediente: "2161802015",
  actuacion_row: 40,
  problem_id: "R1-C3-1",
  source: "expediente",
};

export const citationR2: Citation = {
  expediente: "2161802015",
  actuacion_row: 89,
  problem_id: "R2-C3-1",
  source: "expediente",
};

export const catalogEntry: CatalogEntry = {
  theme: "pas",
  kind: "permiso faltante",
  n_expedientes: 1,
  n_problems: 2,
  citations: [citationR1, citationR2],
};

export function fullReport(): SimilaresResult {
  return {
    similars: [
      {
        id_expediente: "2161802015",
        score: 42,
        reasons: ["misma comuna", "misma tipología exacta"],
        expediente_coverage: "full",
        index_documents: 0,
        documents: [],
        fetch_status: null,
        estado: "Aprobado",
        lon: -70.7,
        lat: -33.5,
        expediente: {
          id: "2161802015",
          source: "montanon/seia-benchmark-data (private submodule, ADR-0014)",
          captured: "2026-12-05",
          actuaciones: [
            {
              row: 2,
              doc_type: "Presentación EIA",
              date: "2024-04-12",
              folio: null,
              numero_oficial: null,
              emisor_kind: "titular",
              agency: null,
              hito: "presentacion",
            },
            {
              row: 40,
              doc_type: "ICSARA 1",
              date: "2024-05-24",
              folio: null,
              numero_oficial: "1234",
              emisor_kind: "sea",
              agency: "Servicio de Evaluación Ambiental",
              hito: "icsara_1",
            },
            {
              row: 41,
              doc_type: "Oficio sin fecha",
              date: null,
              folio: null,
              numero_oficial: null,
              emisor_kind: "oaeca",
              agency: "DGA",
              hito: null,
            },
            {
              row: 113,
              doc_type: "RCA",
              date: "2024-12-20",
              folio: null,
              numero_oficial: null,
              emisor_kind: "sea",
              agency: "Servicio de Evaluación Ambiental",
              hito: "rca",
            },
          ],
          hitos: { presentacion: 2, admision: 3, icsara_1: 40, icsara_2: 89, rca: 113 },
          problems: [
            {
              id: "R1-C3-1",
              round: 1,
              actuacion_row: 40,
              theme: "pas",
              kind: "permiso faltante",
              detectable: true,
              evidence_refs: ["ev-1"],
              outcome: "subsanado",
              summary: "Síntesis sintética del problema",
              agency: "DGA",
            },
          ],
          coverage: {
            rows: 116,
            rows_with_date: 110,
            senders_unclassified: 4,
            level: "full",
            missing: [],
          },
          problems_coverage: {
            mined_rows: [40, 89],
            not_mined_rows: [12],
            level: "full",
            note: "todas las actuaciones relevantes minadas",
          },
        },
      },
      {
        id_expediente: "9999999999",
        score: 7,
        reasons: ["misma región"],
        expediente_coverage: "sin_expediente",
        index_documents: 0,
        documents: [],
        fetch_status: null,
        estado: "No calificado",
        lon: -71.1,
        lat: -34.2,
        expediente: null,
      },
    ],
    timeline: [
      {
        hito: "icsara_1",
        n: 3,
        dates: [
          { expediente: "2143763121", date: "2023-04-10" },
          { expediente: "2152236746", date: "2023-04-13" },
          { expediente: "2161802015", date: "2024-05-24" },
        ],
        mediana_dias_desde_presentacion: 46,
        nota: "días calendario desde presentación",
      },
    ],
    catalog: [catalogEntry],
    prediction: {
      dias_hasta_rca: { value: 253, source: "expediente", citations: [citationR1, citationR2] },
      icsara_rounds: { value: 2, source: "expediente", citations: [citationR1, citationR2] },
      problemas_esperados: [catalogEntry],
      outcome_prevalence: [
        {
          label: "approved",
          label_es: "Aprobado",
          fraction: 0.67,
          citations: ["2143763121", "2161802015"],
        },
        { label: "rejected", label_es: "Rechazado", fraction: 0.33, citations: ["2152236746"] },
      ],
      note: "estimación con tres expedientes",
    },
    coverage: {
      stage: 1,
      widened: [],
      considered: 4,
      sin_expediente: ["9999999999"],
      sin_problemas: ["2143763121"],
      nota: "cobertura sintética",
    },
  };
}

export function emptyReport(): SimilaresResult {
  return {
    similars: [],
    timeline: [],
    catalog: [],
    prediction: {
      dias_hasta_rca: null,
      icsara_rounds: null,
      problemas_esperados: [],
      outcome_prevalence: [],
      note: "sin predicción: ningún proyecto comparable en el inventario",
    },
    coverage: {
      stage: 4,
      widened: ["comuna", "region", "tipologia exacta"],
      considered: 0,
      sin_expediente: [],
      sin_problemas: [],
      nota: "no comparable project in the inventory",
    },
  };
}
