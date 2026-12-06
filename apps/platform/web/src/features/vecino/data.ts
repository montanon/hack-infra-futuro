// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import {
  getCase,
  listCases,
  newIdempotencyKey,
  type Case,
  type CaseEventRequest,
} from "@/api/client";
import {
  getCaseParticipation,
  submitObservation,
  type ParticipationWindow,
} from "@/api/participation";

export type { Case } from "@/api/client";
export type { CaseParticipation, ParticipationWindow } from "@/api/participation";
export type CaseState = Case["state"];
export type CaseEvent = Case["history"][number];
export type KernelEvent = CaseEventRequest["event"];
export type WindowKind = keyof typeof KINDS;
export type WindowStatus = ParticipationWindow["status"];

// The S7 kinds a window may have (packages/db: PARTICIPATION_KINDS); the API sends them as text.
const KINDS = {
  pac: true,
  pac_new_round: true,
  pcpi: true,
  pcpi_new_round: true,
  indigenous_meetings: true,
} as const;

/** The rounds where anyone may file an observation; a PCPI is a consultation with indigenous groups. */
export const takesObservations = (kind: string) => kind === "pac" || kind === "pac_new_round";

export const isWindowKind = (kind: string): kind is WindowKind => Object.hasOwn(KINDS, kind);

/** Kimal – Lo Aguirre's expediente in e-SEIA (corpus: seia/benchmark-kimal-lo-aguirre.md). */
export const KIMAL_SEIA_ID = 2160211381;

export interface Featured {
  caseId: number;
  projectName: string;
  mode: string;
}

/**
 * The case the home features: Kimal's current simulation, where a citizen can file an observation.
 * Its project comes from the replay of the real expediente; of that project's simulations the
 * newest (highest id) is the current one. Null when either is not seeded.
 */
export async function loadFeatured(): Promise<Featured | null> {
  const [replay] = await listCases({ seia_id: KIMAL_SEIA_ID, mode: "replay", limit: 1 });
  if (replay === undefined) return null;
  // Kimal has a handful of simulations; the newest id among the first 100 is the current one.
  const simulations = await listCases({
    project_id: replay.project.id,
    mode: "simulation",
    limit: 100,
  });
  // A fork someone started from a real expediente's step is never the featured case.
  const current = simulations
    .filter((c) => !c.forked)
    .reduce<(typeof simulations)[number] | null>(
      (best, c) => (best === null || c.id > best.id ? c : best),
      null
    );
  return current === null
    ? null
    : { caseId: current.id, projectName: current.project.name, mode: current.mode };
}

export const featuredQuery = queryOptions({
  queryKey: ["vecino", "featured"],
  queryFn: loadFeatured,
});

export function useFeatured() {
  return useQuery(featuredQuery);
}

/** The vecino reads a case as the citizen actor: `enabled` lists what a citizen may do now. */
export const caseQuery = (id: number) =>
  queryOptions({ queryKey: ["vecino", "case", id], queryFn: () => getCase(id, "citizen") });

export const participationQuery = (id: number) =>
  queryOptions({
    queryKey: ["vecino", "participation", id],
    queryFn: () => getCaseParticipation(id),
  });

export function useCase(id: number) {
  return useQuery(caseQuery(id));
}

export function useParticipation(id: number) {
  return useQuery(participationQuery(id));
}

/** A fresh key for one observation draft: a retry of the same text reuses it, an edit does not. */
export const newObservationKey = newIdempotencyKey;

export function useSubmitObservation(caseId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: { processId: number; text: string; key: string }) =>
      submitObservation(caseId, input.processId, input.text, input.key),
    // Either way the windows changed: one more observation, or a window that is no longer open.
    onSettled: () => client.invalidateQueries({ queryKey: participationQuery(caseId).queryKey }),
  });
}
