// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema.gen";

export type Item = components["schemas"]["ItemOut"];

// The page's own origin: the same address as "/" in a browser, and an absolute URL, which the
// Request of Node's fetch (tests) requires.
export const api = createClient<paths>({ baseUrl: window.location.origin });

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
