// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema.gen";

export type Health = components["schemas"]["Health"];

export const api = createClient<paths>({ baseUrl: "/" });

export async function getHealth(): Promise<Health> {
  const { data, response } = await api.GET("/api/health");
  // The 503 has no body schema, so `error` is typed `never`: check the status instead.
  if (!response.ok || data === undefined) throw new Error("The API or its database is unreachable");
  return data;
}
