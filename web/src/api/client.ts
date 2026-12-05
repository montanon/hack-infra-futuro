// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema.gen";

export type Item = components["schemas"]["ItemOut"];

export const api = createClient<paths>({ baseUrl: "/" });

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
