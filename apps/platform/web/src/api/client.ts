// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema.gen";

export type Item = components["schemas"]["ItemOut"];

export const api = createClient<paths>({ baseUrl: "/" });

export async function listItems(limit = 20): Promise<Item[]> {
  const { data, error } = await api.GET("/api/items", { params: { query: { limit } } });
  if (error) throw new Error("Could not load items");
  return data;
}

export async function createItem(name: string): Promise<Item> {
  const { data, error } = await api.POST("/api/items", { body: { name } });
  if (error) throw new Error("Could not create the item");
  return data;
}

export type SimilaresResult = components["schemas"]["SimilaresResultOut"];
export type Similar = components["schemas"]["SimilarOut"];
export type Expediente = components["schemas"]["ExpedienteOut"];
export type UnifiedHito = components["schemas"]["UnifiedHitoOut"];
export type CatalogEntry = components["schemas"]["CatalogEntryOut"];
export type Citation = components["schemas"]["CitationOut"];
export type CitedNumber = components["schemas"]["CitedNumberOut"];
export type Prediction = components["schemas"]["PredictionOut"];
export type Coverage = components["schemas"]["CoverageOut"];

// What the consulta form collects. Optional fields are absent from the query when empty.
export interface SimilaresQuery {
  lon: number;
  lat: number;
  letraTipologia: string;
  comuna?: string;
  inversionUs?: number;
}

export async function listSimilares(query: SimilaresQuery): Promise<SimilaresResult> {
  const { data, error } = await api.GET("/api/similares", {
    params: {
      query: {
        lon: query.lon,
        lat: query.lat,
        letra_tipologia: query.letraTipologia,
        comuna: query.comuna ?? null,
        inversion_us: query.inversionUs ?? null,
      },
    },
  });
  if (error) throw new Error("No se pudo cargar el informe de proyectos similares");
  return data;
}
