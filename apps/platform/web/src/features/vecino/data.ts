// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import { getCase, newIdempotencyKey, type Case } from "@/api/client";
import {
  getCaseParticipation,
  submitObservation,
  type ParticipationWindow,
} from "@/api/participation";

export type { Case } from "@/api/client";
export type { CaseParticipation, ParticipationWindow } from "@/api/participation";
export type CaseState = Case["state"];
export type CaseEvent = Case["history"][number];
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

export const isWindowKind = (kind: string): kind is WindowKind => Object.hasOwn(KINDS, kind);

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
