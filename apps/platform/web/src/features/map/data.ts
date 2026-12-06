import { queryOptions, useQuery } from "@hif/web/query";

import { getExpediente, listSimilares } from "@/api/client";

// The feature's data edge (ADR-0021): the only place the map feature calls src/api.
export { listSimilares as loadSimilares };
export type { ExpedienteFicha } from "@/api/client";

/** One expediente's ficha for the panel (HIF-51); the seia id is the project id on the map. */
export const expedienteFichaQuery = (seiaId: number) =>
  queryOptions({
    queryKey: ["mapa", "expediente", seiaId],
    queryFn: () => getExpediente(seiaId),
  });

export function useExpedienteFicha(seiaId: number) {
  return useQuery(expedienteFichaQuery(seiaId));
}
