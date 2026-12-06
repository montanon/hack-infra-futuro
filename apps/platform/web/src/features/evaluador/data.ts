// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import { useRef } from "react";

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
 * legal source, and the case is read again (another writer may have moved it); a step taken
 * replaces the cached case, so the view shows the new state at once. A retry after a failed send
 * reuses that move's idempotency key, so a step the server took but whose answer was lost is not
 * taken twice; the key is dropped once the kernel has answered.
 */
export function useTakeMove(caseId: number, actor: EvaluatorActor) {
  const client = useQueryClient();
  const keys = useRef(new Map<Move["event"], string>());
  const keyFor = (move: Move["event"]) => {
    const known = keys.current.get(move);
    if (known !== undefined) return known;
    const fresh = newIdempotencyKey();
    keys.current.set(move, fresh);
    return fresh;
  };
  const query = caseQuery(caseId, actor);
  return useMutation({
    mutationFn: (move: Move["event"]) =>
      applyCaseEvent(caseId, { event: move, actor, idempotency_key: keyFor(move), facts: [] }),
    onSuccess: (outcome, move) => {
      keys.current.delete(move);
      if (outcome.ok) client.setQueryData(query.queryKey, outcome.case);
      else void client.invalidateQueries({ queryKey: query.queryKey });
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
