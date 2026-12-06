import { listSimilares } from "@/api/client";

// The feature's data edge (ADR-0021): the only place the similares feature calls src/api.
export { listSimilares as loadSimilares };
