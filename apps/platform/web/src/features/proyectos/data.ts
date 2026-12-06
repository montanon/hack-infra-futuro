// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useQuery } from "@hif/web/query";

import { getProject, listProjectsNear, type Point } from "@/api/client";

export type { NearbyProject, Point, Project } from "@/api/client";

/** Where the screen opens: central Santiago, where most projects are. */
export const START: Point = { lon: -70.65, lat: -33.45 };
/** How far around the map's centre to look, within the API's 200 km. */
export const RADIUS_M = 50_000;
/** At most this many projects at once, the API's page limit. */
export const LIMIT = 100;

/** Rounded so that a small pan of the map reuses the cached answer (~1 km). */
const round = (degrees: number) => Math.round(degrees * 100) / 100;

export const projectsNearQuery = (here: Point) => {
  const point = { lon: round(here.lon), lat: round(here.lat) };
  return queryOptions({
    queryKey: ["proyectos", "near", point.lon, point.lat],
    queryFn: () => listProjectsNear(point, RADIUS_M, LIMIT),
    // While a pan's new answer loads, the dots and rows of the last one stay.
    placeholderData: (previous) => previous,
  });
};

export const projectQuery = (id: number) =>
  queryOptions({ queryKey: ["proyectos", "project", id], queryFn: () => getProject(id) });

export function useProjectsNear(here: Point) {
  return useQuery(projectsNearQuery(here));
}

export function useProject(id: number) {
  return useQuery(projectQuery(id));
}
