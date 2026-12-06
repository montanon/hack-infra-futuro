// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema.gen";

export type Item = components["schemas"]["ItemOut"];
export type Me = components["schemas"]["MeOut"];
export type AuthConfig =
  | components["schemas"]["CognitoAuthConfig"]
  | components["schemas"]["DevAuthConfig"]
  | components["schemas"]["DisabledAuthConfig"];

// The page's own origin: the same address as "/" in a browser, and an absolute URL, which the
// Request of Node's fetch (tests) requires.
export const api = createClient<paths>({ baseUrl: window.location.origin });

// ADR-0029: every request carries the signed-in user's access token, when there is one. The auth
// feature sets the source once it knows how this deploy signs people in.
let accessToken: () => Promise<string | null> = () => Promise.resolve(null);

export function setAccessTokenSource(source: () => Promise<string | null>): void {
  accessToken = source;
}

api.use({
  async onRequest({ request }) {
    const token = await accessToken();
    if (token !== null) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
});

export async function getAuthConfig(): Promise<AuthConfig> {
  const { data } = await api.GET("/api/auth/config");
  if (data === undefined) throw new Error("Could not load the sign-in configuration");
  return data;
}

export async function getMe(): Promise<Me> {
  const { data } = await api.GET("/api/me");
  if (data === undefined) throw new Error("Not signed in");
  return data;
}

export async function listItems(limit = 20): Promise<Item[]> {
  const { data } = await api.GET("/api/items", { params: { query: { limit } } });
  if (data === undefined) throw new Error("Could not load items");
  return data;
}

export async function createItem(name: string): Promise<Item> {
  const { data } = await api.POST("/api/items", { body: { name } });
  if (data === undefined) throw new Error("Could not create the item");
  return data;
}

export type Case = components["schemas"]["CaseOut"];
export type CaseEventRequest = components["schemas"]["CaseEventIn"];
export type StepRejected = components["schemas"]["StepRejectedOut"];

/** A case's state, its history, and (with `actor`) the events that actor may fire now. */
export async function getCase(caseId: number, actor?: CaseEventRequest["actor"]): Promise<Case> {
  const { data, error } = await api.GET("/api/cases/{case_id}", {
    params: { path: { case_id: caseId }, query: actor ? { actor } : {} },
  });
  if (error !== undefined || data === undefined)
    throw new Error(`Could not load case ${String(caseId)}`);
  return data;
}

/** A fresh idempotency key for one step; reuse it, unchanged, when retrying that same step. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/**
 * One kernel step. A 409 (the kernel rejects it, the case changed, or the key was used for another
 * step) resolves to the reason and the legal source; any other failure throws with its status.
 */
export async function applyCaseEvent(
  caseId: number,
  request: CaseEventRequest
): Promise<{ ok: true; case: Case } | { ok: false; rejected: StepRejected }> {
  const { data, error, response } = await api.POST("/api/cases/{case_id}/events", {
    params: { path: { case_id: caseId } },
    body: request,
  });
  if (response.status === 409 && error !== undefined && "reason" in error) {
    return { ok: false, rejected: error };
  }
  if (data === undefined) {
    throw new Error(
      `Could not apply ${request.event} to case ${String(caseId)} (HTTP ${String(response.status)})`
    );
  }
  return { ok: true, case: data };
}

export type NearbyProject = components["schemas"]["NearbyProjectOut"];
export type Project = components["schemas"]["ProjectOut"];

/** A point on the map, in degrees (WGS84). */
export interface Point {
  lon: number;
  lat: number;
}

/** Projects within `radiusM` metres of the point, nearest first (HIF-81). */
export async function listProjectsNear(
  here: Point,
  radiusM: number,
  limit: number
): Promise<NearbyProject[]> {
  const { data } = await api.GET("/api/projects", {
    params: { query: { lon: here.lon, lat: here.lat, radius_m: radiusM, limit } },
  });
  // Test data, not error: a failure with an empty body (a proxy with no API behind it) has an
  // empty, falsy error.
  if (data === undefined) throw new Error("No se pudieron cargar los proyectos cercanos.");
  return data;
}

/** One project with its expedientes, comunas and regions (HIF-81). */
export async function getProject(id: number): Promise<Project> {
  const { data, response } = await api.GET("/api/projects/{project_id}", {
    params: { path: { project_id: id } },
  });
  // A 404 (the id no longer names a project) and any other failure come back with no data.
  if (data === undefined) {
    throw new Error(
      response.status === 404 ? "Este proyecto ya no existe." : "No se pudo cargar el proyecto."
    );
  }
  return data;
}

export type SimilaresResult = components["schemas"]["SimilaresResultOut"];
export type Similar = components["schemas"]["SimilarOut"];
export type Expediente = components["schemas"]["ExpedientePackOut"];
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

export type ExpedienteFicha = components["schemas"]["ExpedienteFichaOut"];

/**
 * One expediente's ficha (HIF-51): what the inventory carries, plus the mined pack — full
 * actuaciones and observaciones — only for the expedientes we have actually mined. `pack`
 * is `null` for the rest, never an invented history.
 */
export async function getExpediente(seiaId: number): Promise<ExpedienteFicha> {
  let answer;
  try {
    answer = await api.GET("/api/expedientes/{seia_id}", {
      params: { path: { seia_id: seiaId } },
    });
  } catch (error: unknown) {
    // fetch rejects with a TypeError only when no answer came back at all: never call that a
    // missing expediente. Anything else (an unreadable body, an abort) keeps its own error.
    if (!(error instanceof TypeError)) throw error;
    throw new Error("No pudimos conectar con la plataforma. Revisa tu conexión y reintenta.", {
      cause: error,
    });
  }
  const { data, response } = answer;
  if (data === undefined) {
    throw new Error(
      response.status === 404
        ? "Este expediente no está cargado en la plataforma."
        : "No se pudo cargar el expediente."
    );
  }
  return data;
}
