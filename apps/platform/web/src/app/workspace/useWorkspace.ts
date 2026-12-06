// The workspace's data, from the API functions a role's data code hands it: app/ never calls
// src/api itself (ADR-0021), so the calls come in as `source`.
import { useMutation, useQuery, useQueryClient } from "@hif/web/query";

import type { Case, CaseFilters, CaseSummary } from "@/api/client";

import { type Actor } from "../roles";
import { collapse, detailTargets } from "./rows";

/** The API calls the workspace needs: `listCases`, `getCase`, `isFollowingCase`, `setFollowingCase`. */
export interface CaseSource {
  listCases: (filters: CaseFilters) => Promise<CaseSummary[]>;
  getCase: (caseId: number, actor?: Actor) => Promise<Case>;
  isFollowing: (caseId: number) => Promise<boolean>;
  setFollowing: (caseId: number, following: boolean) => Promise<void>;
}

const KEY = ["workspace"] as const;

/**
 * Per case: its detail with the actor's moves, or undefined when that one failed. When every
 * call fails the query fails, so the list never reads "nothing is waiting" from no answers.
 */
async function details(source: CaseSource, ids: number[], actor: Actor) {
  const settled = await Promise.allSettled(ids.map((id) => source.getCase(id, actor)));
  if (settled.every((r) => r.status === "rejected")) throw new Error("No case answered");
  return new Map(
    settled.flatMap((r, i) => (r.status === "fulfilled" ? [[ids[i] ?? 0, r.value] as const] : []))
  );
}

/** Per case that can be followed (not a real expediente): whether the caller follows it. */
async function follows(source: CaseSource, ids: number[]) {
  const settled = await Promise.allSettled(ids.map((id) => source.isFollowing(id)));
  return new Map(
    settled.flatMap((r, i) => (r.status === "fulfilled" ? [[ids[i] ?? 0, r.value] as const] : []))
  );
}

export function useWorkspace(source: CaseSource, actor: Actor, filters: CaseFilters = {}) {
  const list = useQuery({
    // By actor: each role lists its own cases (the titular only its own), so a role switch never reuses another role's list.
    queryKey: [...KEY, "list", actor, filters],
    queryFn: () => source.listCases({ ...filters, limit: 100 }),
  });
  const rows = list.data ?? [];
  const targets = detailTargets(collapse(rows).main);
  const followable = rows.filter((r) => r.mode !== "replay").map((r) => r.id);
  const detail = useQuery({
    queryKey: [...KEY, "details", actor, targets],
    queryFn: () => details(source, targets, actor),
    enabled: targets.length > 0,
  });
  const followed = useQuery({
    queryKey: [...KEY, "follows", followable],
    queryFn: () => follows(source, followable),
    enabled: followable.length > 0,
  });
  // A disabled query stays pending; only a query that runs leaves the moves unknown.
  const moves =
    targets.length === 0 || detail.isSuccess ? "ready" : detail.isError ? "failed" : "pending";
  return { list, detail, followed, moves } as const;
}

/** Follows or unfollows a case; the caller shows the change at once and undoes it on failure. */
export function useSetFollowing(source: CaseSource) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ caseId, following }: { caseId: number; following: boolean }) =>
      source.setFollowing(caseId, following),
    // The notifications' own follow button reads the same state, per case.
    onSettled: (_data, _error, { caseId }) =>
      client.invalidateQueries({ queryKey: ["follow", caseId] }),
  });
}
