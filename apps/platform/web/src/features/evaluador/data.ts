// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import { applyCaseEvent, getCase, newIdempotencyKey } from "@/api/client";
import type { Case } from "@/api/client";

import type { EvaluatorActor } from "./role";

export type { Case, StepRejected } from "@/api/client";
export type Move = Case["enabled"][number];
export type TimelineEntry = Case["history"][number];

/** The case with the moves `actor` may take now (`enabled`) and its history. */
export const caseQuery = (caseId: number, actor: EvaluatorActor) =>
  queryOptions({
    queryKey: ["evaluador", "case", caseId, actor],
    queryFn: () => getCase(caseId, actor),
  });

export function useCase(caseId: number, actor: EvaluatorActor) {
  return useQuery(caseQuery(caseId, actor));
}

/**
 * Takes one move through the kernel. A refusal resolves (not throws) with the kernel's reason and
 * legal source; a step taken replaces the cached case, so the view shows the new state at once.
 */
export function useTakeMove(caseId: number, actor: EvaluatorActor) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (move: Move["event"]) =>
      applyCaseEvent(caseId, {
        event: move,
        actor,
        idempotency_key: newIdempotencyKey(),
        facts: [],
      }),
    onSuccess: (outcome) => {
      if (outcome.ok) client.setQueryData(caseQuery(caseId, actor).queryKey, outcome.case);
    },
  });
}

/** One case waiting on the evaluator, as the queue shows it. */
export interface QueueCase {
  id: number;
  project: string;
  state: string;
  /** Días hábiles until the case's legal deadline; null when the API gives no deadline. */
  businessDaysLeft: number | null;
}

/** Nearest deadline first; cases with no deadline last, by id. */
export function byDeadline(cases: readonly QueueCase[]): QueueCase[] {
  const key = (c: QueueCase) => c.businessDaysLeft ?? Number.POSITIVE_INFINITY;
  return [...cases].sort((a, b) => key(a) - key(b) || a.id - b.id);
}

/**
 * One ICSARA observation (S5 tables) as the screen shows it. A view model, not an API type: once
 * HIF-142's `GET /api/cases/{id}/icsara` is in the schema, a query here maps its rows to this.
 */
export interface IcsaraObservation {
  key: string;
  chapter: string;
  number: string;
  /** SEA's text; null where only the numbering is loaded. */
  text: string | null;
}
