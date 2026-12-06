// The health feature's data code: the only file of the feature that calls the API (ADR-0021).
import { queryOptions, useQuery } from "@hif/web/query";

import { getHealth } from "@/api/client";

export const healthQuery = queryOptions({
  queryKey: ["health"],
  queryFn: getHealth,
  refetchInterval: 30_000,
});

export const useHealth = () => useQuery(healthQuery);
