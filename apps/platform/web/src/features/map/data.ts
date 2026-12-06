import { listSimilares } from "@/api/client";

// The feature's data edge (ADR-0021): the only place the map feature calls src/api.
export { listSimilares as loadSimilares };
