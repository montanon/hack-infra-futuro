// The feature's data: the only file here that may call @/api (ADR-0021).
import { useEffect, useState } from "react";

import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import {
  getExpediente,
  getProject,
  listCases,
  listMapProjects,
  listSimilares,
  retryExpedienteFetch,
  type Box,
  type MapProject,
} from "@/api/client";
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

const outcome = (status: string | null): Outcome =>
  status === null ? "unknown" : (OUTCOME_BY_STATUS[status] ?? "unknown");

const instrument = (value: string | null): Instrument | null =>
  value === "DIA" || value === "EIA" ? value : null;

/** Pure: one API row becomes one map project; what e-SEIA leaves empty stays null. */
export function toMapProject(p: MapProject): Project {
  return {
    id: p.id,
    name: p.name,
    position: [p.lon, p.lat],
    instrument: instrument(p.instrument),
    status: outcome(p.listing_status),
    comuna: p.comunas_text,
    sector: p.typology_name,
    year: p.filed_on === null ? null : Number(p.filed_on.slice(0, 4)),
    seiaId: p.seia_id,
  };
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
    queryFn: async (): Promise<MapData> => {
      const found = await listMapProjects(box);
      return {
        projects: found.projects.map(toMapProject),
        truncated: found.truncated,
        offshore: found.offshore,
      };
    },
  });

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

/** Past this long of pending or running, the ficha stops polling and says it could not (HIF-253). */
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
  const [gaveUp, setGaveUp] = useState(false);
  const options = expedienteFichaQuery(seiaId, gaveUp);
  const query = useQuery(options);
  // The stored data, not the selected one: giving up must not look like the fetch ended.
  const fetching = isFetching(client.getQueryData<ExpedienteFicha>(options.queryKey));
  useEffect(() => {
    if (!fetching) return undefined;
    const timer = setTimeout(() => {
      setGaveUp(true);
    }, MAX_POLL_MS);
    return () => {
      clearTimeout(timer);
      setGaveUp(false);
    };
  }, [fetching, seiaId]);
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
