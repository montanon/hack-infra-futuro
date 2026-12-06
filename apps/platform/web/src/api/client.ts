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

export type Case = components["schemas"]["CaseOut"];
export type CaseEventRequest = components["schemas"]["CaseEventIn"];
export type StepRejected = components["schemas"]["StepRejectedOut"];

/** A case's state, its history, and (with `actor`) the events that actor may fire now. */
export async function getCase(caseId: number, actor?: CaseEventRequest["actor"]): Promise<Case> {
  const { data, error } = await api.GET("/api/cases/{case_id}", {
    params: { path: { case_id: caseId }, query: actor ? { actor } : {} },
  });
  if (error !== undefined || data === undefined)
    throw new Error(`Could not load case ${String(caseId)}`);
  return data;
}

/** A fresh idempotency key for one step; reuse it, unchanged, when retrying that same step. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/**
 * One kernel step. A 409 (the kernel rejects it, the case changed, or the key was used for another
 * step) resolves to the reason and the legal source; any other failure throws with its status.
 */
export async function applyCaseEvent(
  caseId: number,
  request: CaseEventRequest
): Promise<{ ok: true; case: Case } | { ok: false; rejected: StepRejected }> {
  const { data, error, response } = await api.POST("/api/cases/{case_id}/events", {
    params: { path: { case_id: caseId } },
    body: request,
  });
  if (response.status === 409 && error !== undefined && "reason" in error) {
    return { ok: false, rejected: error };
  }
  if (data === undefined) {
    throw new Error(
      `Could not apply ${request.event} to case ${String(caseId)} (HTTP ${String(response.status)})`
    );
  }
  return { ok: true, case: data };
}
