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

/**
 * One case waiting on the evaluator, as the queue shows it: a view of HIF-139's CaseSummaryOut
 * (`GET /api/cases?actor=`), mapped here once that endpoint is in the schema.
 */
export interface QueueCase {
  id: number;
  project: string;
  state: string;
  /** When the case last moved (ISO date-time). */
  lastStepAt: string;
  /** Loaded from e-SEIA history rather than lived on the platform. */
  imported: boolean;
  /** Días hábiles until the legal deadline; null until the legal clock gives one. */
  businessDaysLeft: number | null;
}

/** Nearest deadline first; cases with none after, most recently moved first, then newest id. */
export function byDeadline(cases: readonly QueueCase[]): QueueCase[] {
  const days = (c: QueueCase) => c.businessDaysLeft ?? Number.POSITIVE_INFINITY;
  return [...cases].sort(
    (a, b) =>
      days(a) - days(b) || Date.parse(b.lastStepAt) - Date.parse(a.lastStepAt) || b.id - a.id
  );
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
