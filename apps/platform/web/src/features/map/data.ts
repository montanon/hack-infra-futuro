// The feature's data: the only file here that may call @/api (ADR-0021).
import { useEffect, useState } from "react";

import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@hif/web/query";

import {
  getExpediente,
  getProject,
  listCases,
  listMapProjects,
  listSimilares,
  retryExpedienteFetch,
  type Box,
  type MapProjects,
} from "@/api/client";
import { preloadCrossOrigin } from "@/api/preload";
import { basemapPreloads } from "@/map/mapStyle";
import type { Outcome } from "@/map/outcomes";
import type { Instrument, Project } from "@/map/project";

/** All of Chile, Rapa Nui included: the national view, in one bounded request (HIF-131). */
export const CHILE: Box = { west: -110, south: -56.5, east: -66, north: -17 };

/**
 * e-SEIA's listing status, mapped onto the outcomes of the map's legend. Only the statuses that
 * the legend's "no aprobado" bucket names go into it (rechazados, revocados, no calificados,
 * desistidos o no admitidos). Any other status (caducado, abandonado, renuncia RCA, or one
 * e-SEIA adds later) shows as unknown, rather than in a bucket the legend does not claim for it.
 */
const OUTCOME_BY_STATUS: Record<string, Outcome> = {
  Aprobado: "aprobado",
  "En Calificación": "en_calificacion",
  Rechazado: "no_aprobado",
  Revocado: "no_aprobado",
  "No calificado": "no_aprobado",
  Desistido: "no_aprobado",
  "No Admitido a Tramitación": "no_aprobado",
};

const outcome = (status: string): Outcome => OUTCOME_BY_STATUS[status] ?? "unknown";

const instrument = (value: string): Instrument | null =>
  value === "DIA" || value === "EIA" ? value : null;

type Coded = MapProjects["instrument"];

/** Each dictionary value mapped once, so the per-project loop is an array lookup (HIF-247). */
function decodeColumn<T>(column: Coded, count: number, name: string, map: (v: string) => T) {
  const values = column.values.map(map);
  if (column.codes.length !== count) throw incomplete(name);
  return (i: number): T | null => {
    const code = column.codes[i];
    if (code === null || code === undefined) return null;
    const value = values[code];
    if (value === undefined) throw incomplete(name);
    return value;
  };
}

function incomplete(column: string): Error {
  return new Error(`La respuesta del mapa llegó incompleta (columna ${column}).`);
}

/**
 * Pure: the API's columns (one list per field, HIF-247) become one map project each, in one pass.
 * What e-SEIA leaves empty stays null; a column of the wrong length or a code outside its
 * dictionary is an error the map shows, never a silently shorter or shifted map.
 */
export function decodeMapProjects(found: MapProjects): MapData {
  const { count } = found;
  for (const [name, column] of [
    ["id", found.id],
    ["seia_id", found.seia_id],
    ["name", found.name],
    ["lon", found.lon],
    ["lat", found.lat],
    ["filed_year", found.filed_year],
  ] as const) {
    if (column.length !== count) throw incomplete(name);
  }
  const row = rowReader(found);
  const projects = new Array<Project>(count);
  for (let i = 0; i < count; i += 1) projects[i] = row(i);
  return { projects, truncated: found.truncated, offshore: found.offshore };
}

/** Reads project `i` from columns whose lengths `decodeMapProjects` has checked. */
function rowReader(found: MapProjects): (i: number) => Project {
  const { count } = found;
  const instrumentOf = decodeColumn(found.instrument, count, "instrument", instrument);
  const statusOf = decodeColumn(found.listing_status, count, "listing_status", outcome);
  const sectorOf = decodeColumn(found.typology_name, count, "typology_name", (v) => v);
  const comunaOf = decodeColumn(found.comunas_text, count, "comunas_text", (v) => v);
  return (i) => ({
    id: found.id[i] ?? 0,
    name: found.name[i] ?? "",
    position: [found.lon[i] ?? 0, found.lat[i] ?? 0],
    instrument: instrumentOf(i),
    status: statusOf(i) ?? "unknown",
    comuna: comunaOf(i),
    sector: sectorOf(i),
    year: found.filed_year[i] ?? null,
    seiaId: found.seia_id[i] ?? null,
  });
}

export interface MapData {
  projects: Project[];
  /** The API's limit cut the list: the map says so instead of passing for complete. */
  truncated: boolean;
  /** Points in the box that lie off Chile's territory (HIF-70's rule): never drawn, but counted. */
  offshore: number;
}

export const mapProjectsQuery = (box: Box) =>
  queryOptions({
    queryKey: ["map", "projects", box.west, box.south, box.east, box.north],
    queryFn: async (): Promise<MapData> => decodeMapProjects(await listMapProjects(box)),
  });

/**
 * Starts the map's data as soon as the app knows the map is opening, in parallel with the map's
 * ~540 KB of libraries instead of after them (HIF-247): the national projects, which the screen then
 * reuses, and the basemap's first requests.
 */
export function prefetchMap(client: QueryClient): Promise<void> {
  // The basemap's style and TileJSON too: MapLibre would ask for them only once its ~1 MB has run.
  preloadCrossOrigin(basemapPreloads());
  return prefetchMapProjects(client);
}

export function prefetchMapProjects(client: QueryClient): Promise<void> {
  // A failure stays in the cache for the screen's own query to show and retry; it never throws here.
  return client.query(mapProjectsQuery(CHILE)).then(
    () => undefined,
    () => undefined
  );
}

export const projectQuery = (id: number) =>
  queryOptions({ queryKey: ["map", "project", id], queryFn: () => getProject(id) });

export function useMapProjects(box: Box = CHILE) {
  return useQuery(mapProjectsQuery(box));
}

export function useProject(id: number) {
  return useQuery(projectQuery(id));
}

// The similares consulta's loader (HIF-46), handed to SimilaresConsulta by MapScreen.
export { listSimilares as loadSimilares };
import type { ExpedienteFicha } from "@/api/client";
export type { ExpedienteFicha };

const POLL_MS = 2000;

/** True while the on-demand fetch of the expediente is still in flight (HIF-228). */
export function isFetching(ficha: ExpedienteFicha | undefined): boolean {
  return ficha?.fetch?.status === "pending" || ficha?.fetch?.status === "running";
}

/** Past this long of a running fetch with no new document, the ficha stops polling and says it could not (HIF-253).
 * A pending one is left to the API, which reports `stalled` only when no worker is taking the queue. */
export const MAX_POLL_MS = 3 * 60_000;

/** The ficha as the panel shows it once polling gave up: an unfinished fetch counts as stalled. */
function giveUp(ficha: ExpedienteFicha): ExpedienteFicha {
  return isFetching(ficha) && ficha.fetch !== null
    ? { ...ficha, fetch: { ...ficha.fetch, status: "stalled" } }
    : ficha;
}

/** One expediente's ficha for the panel (HIF-51): the one a map point is drawn at (`Project.seiaId`). */
export const expedienteFichaQuery = (seiaId: number, gaveUp = false) =>
  queryOptions({
    queryKey: ["mapa", "expediente", seiaId],
    queryFn: () => getExpediente(seiaId),
    // Poll while the e-SEIA fetch runs; stop once it is done, failed or blocked (HIF-228), or
    // once we gave up waiting (HIF-253).
    refetchInterval: (query) => (!gaveUp && isFetching(query.state.data) ? POLL_MS : false),
    select: (ficha) => (gaveUp ? giveUp(ficha) : ficha),
  });

export function useExpedienteFicha(seiaId: number) {
  const client = useQueryClient();
  // The stored data, not the selected one: giving up must not look like the fetch ended. The wait is
  // keyed on the running fetch's progress, so each new document (or a retry) starts it over.
  const fetch = client.getQueryData<ExpedienteFicha>(expedienteFichaQuery(seiaId).queryKey)?.fetch;
  const waiting =
    fetch?.status === "running" ? `${String(seiaId)}:${String(fetch.documents_done)}` : null;
  const [gaveUpOn, setGaveUpOn] = useState<string | null>(null);
  const query = useQuery(expedienteFichaQuery(seiaId, waiting !== null && gaveUpOn === waiting));
  useEffect(() => {
    if (waiting === null) return undefined;
    const timer = setTimeout(() => {
      setGaveUpOn(waiting);
    }, MAX_POLL_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [waiting]);
  return query;
}

/** Ask for the e-SEIA fetch again, then reload the ficha. */
export function useRetryExpedienteFetch(seiaId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => retryExpedienteFetch(seiaId),
    onSuccess: () => client.invalidateQueries({ queryKey: expedienteFichaQuery(seiaId).queryKey }),
  });
}

/** The case replaying a project's real expediente, by its e-SEIA id; null when there is none. */
export async function findProjectCase(seiaId: number): Promise<number | null> {
  const [found] = await listCases({ seia_id: seiaId, mode: "replay", limit: 1 });
  return found?.id ?? null;
}
