// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema.gen";

export type Item = components["schemas"]["ItemOut"];
export type Me = components["schemas"]["MeOut"];
export type AuthConfig =
  | components["schemas"]["CognitoAuthConfig"]
  | components["schemas"]["DevAuthConfig"]
  | components["schemas"]["DisabledAuthConfig"];

export const api = createClient<paths>({ baseUrl: "/" });

// ADR-0026: every request carries the signed-in user's access token, when there is one. The auth
// feature sets the source once it knows how this deploy signs people in.
let accessToken: () => Promise<string | null> = () => Promise.resolve(null);

export function setAccessTokenSource(source: () => Promise<string | null>): void {
  accessToken = source;
}

api.use({
  async onRequest({ request }) {
    const token = await accessToken();
    if (token !== null) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
});

export async function getAuthConfig(): Promise<AuthConfig> {
  const { data } = await api.GET("/api/auth/config");
  if (data === undefined) throw new Error("Could not load the sign-in configuration");
  return data;
}

export async function getMe(): Promise<Me> {
  const { data } = await api.GET("/api/me");
  if (data === undefined) throw new Error("Not signed in");
  return data;
}

export async function listItems(limit = 20): Promise<Item[]> {
  const { data } = await api.GET("/api/items", { params: { query: { limit } } });
  if (data === undefined) throw new Error("Could not load items");
  return data;
}

export async function createItem(name: string): Promise<Item> {
  const { data } = await api.POST("/api/items", { body: { name } });
  if (data === undefined) throw new Error("Could not create the item");
  return data;
}
