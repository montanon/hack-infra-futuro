// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import { useRef } from "react";

import {
  applyCaseEvent,
  getCase,
  getProject,
  isFollowingCase,
  listCaseDocuments,
  listCaseIcsaras,
  listCases,
  listIcsaraAnswers,
  newIdempotencyKey,
  setFollowingCase,
  startSimulation as postSimulation,
} from "@/api/client";
import type { Case, CaseEventRequest, CaseSummary } from "@/api/client";
import { getCaseParticipation } from "@/api/participation";

import { moveGroups } from "./moveGroups";

export type { Case, CaseDocument, Icsara, IcsaraAnswer, StepRejected } from "@/api/client";
export type { ParticipationWindow } from "@/api/participation";
export type Move = Case["enabled"][number];
export type TimelineEntry = Case["history"][number];
/** Anyone who may take a step from the platform; the clock is the system's own. */
export type CaseActor = Exclude<CaseEventRequest["actor"], "clock">;

/** Every actor's view of one case shares this key prefix, so one step refreshes them all. */
const caseKey = (caseId: number) => ["evaluador", "case", caseId] as const;
/** Every actor's queue; a step taken may move a case in or out of any of them. */
const queueKey = ["evaluador", "queue"] as const;
/** app/case's frame and app/workspace's list cache under these prefixes; a step stales both. */
const APP_KEYS = [["case-frame"], ["workspace"]] as const;

/**
 * Whether the case is a demo run. `mode` joins CaseOut with HIF-139 (#134); until the schema
 * has it, a case without the field is not a simulation. Once `make gen-api` brings it in, this
 * becomes `c.mode === "simulation"`.
 */
export function isSimulation(c: Case): boolean {
  return "mode" in c && c.mode === "simulation";
}

/** The case with the moves `actor` may take now (`enabled`) and its history. */
export const caseQuery = (caseId: number, actor: CaseActor) =>
  queryOptions({
    queryKey: [...caseKey(caseId), actor],
    queryFn: () => getCase(caseId, actor),
  });

export function useCase(caseId: number, actor: CaseActor) {
  return useQuery(caseQuery(caseId, actor));
}

/**
 * Takes one move through the kernel. A refusal resolves (not throws) with the kernel's reason and
 * legal source. A step taken replaces this actor's cached case, so the view shows the new state at
 * once; either way every actor's view of the case is read again (another writer may have moved
 * it, and the others' moves change with the state). A retry after a failed send
 * reuses that move's idempotency key, so a step the server took but whose answer was lost is not
 * taken twice; the key is dropped once the kernel has answered.
 */
export function useTakeMove(caseId: number, actor: CaseActor) {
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
      applyCaseEvent(caseId, { event: move, actor, idempotency_key: keyFor(move) }),
    onSuccess: (outcome, move) => {
      keys.current.delete(move);
      if (outcome.ok) client.setQueryData(query.queryKey, outcome.case);
      void client.invalidateQueries({ queryKey: caseKey(caseId) });
      void client.invalidateQueries({ queryKey: queueKey });
      // The case page's frame (ribbon, deadlines) and the workspace's rows cache under app/'s keys.
      for (const queryKey of APP_KEYS) void client.invalidateQueries({ queryKey });
    },
  });
}

/**
 * One case waiting on the evaluator, as the queue shows it: a view of HIF-139's CaseSummaryOut
 * (`GET /api/cases?actor=`).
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

function toQueueCase(s: CaseSummary): QueueCase {
  return {
    id: s.id,
    project: s.project.name,
    state: s.state,
    lastStepAt: s.last_step_at,
    imported: s.imported,
    businessDaysLeft: s.business_days_left ?? null,
  };
}

/** The cases where `actor` has a kernel move now: what waits on them. */
export function useQueue(actor: CaseActor) {
  return useQuery({
    queryKey: [...queueKey, actor],
    queryFn: async () => (await listCases({ actor })).map(toQueueCase),
  });
}

/** Nearest deadline first; cases with none after, most recently moved first, then newest id. */
export function byDeadline(cases: readonly QueueCase[]): QueueCase[] {
  const days = (c: QueueCase) => c.businessDaysLeft ?? Number.POSITIVE_INFINITY;
  return [...cases].sort(
    (a, b) =>
      days(a) - days(b) || Date.parse(b.lastStepAt) - Date.parse(a.lastStepAt) || b.id - a.id
  );
}

/** The API calls the case page's frame makes, reading the case as `actor` (app/case loaders). */
export function frameLoaders(actor: CaseActor) {
  return {
    viewer: `evaluador:${actor}`,
    getCase: (caseId: number) => getCase(caseId, actor),
    getParticipation: getCaseParticipation,
    getProject,
    listDocuments: listCaseDocuments,
  };
}

/** The API calls the case list makes (app/workspace's CaseSource). */
export const caseSource = {
  listCases: (filters: Parameters<typeof listCases>[0]) => listCases(filters),
  getCase: (caseId: number, actor?: CaseEventRequest["actor"]) => getCase(caseId, actor),
  isFollowing: (caseId: number) => isFollowingCase(caseId),
  setFollowing: (caseId: number, following: boolean) => setFollowingCase(caseId, following),
};

/** "Te toca" for the evaluador: the first move of "Ahora te toca" (moveGroups), or nothing. */
export function evaluadorNextMove(detail: Case): { label: string } | null {
  const first = moveGroups(detail).find((g) => g.key === "now")?.moves[0];
  return first === undefined ? null : { label: first.label };
}

/** The case's ICSARAs with their observations (`GET /cases/{id}/icsara`). */
export function useCaseIcsaras(caseId: number) {
  return useQuery({
    queryKey: ["evaluador", "icsara", caseId],
    queryFn: () => listCaseIcsaras(caseId),
  });
}

/**
 * The titular's answers to one ICSARA of the case (HIF-213), read only once `enabled` (the Adenda
 * answering it was filed). A 403 or any failure is the query's error; the observations stand.
 */
export function useIcsaraAnswers(caseId: number, icsaraId: number, enabled: boolean) {
  return useQuery({
    queryKey: ["evaluador", "answers", caseId, icsaraId],
    queryFn: () => listIcsaraAnswers(caseId, icsaraId),
    enabled,
  });
}

/** The case's participation windows with the observations each received. */
export function useCaseParticipation(caseId: number) {
  return useQuery({
    queryKey: ["evaluador", "participation", caseId],
    queryFn: () => getCaseParticipation(caseId),
  });
}

/** The e-SEIA page of the project's newest expediente, once its project is known; else null. */
export function useExpedienteUrl(projectId: number | null) {
  return useQuery({
    queryKey: ["evaluador", "expediente-url", projectId],
    queryFn: async () =>
      projectId === null ? null : ((await getProject(projectId)).expedientes[0]?.url ?? null),
    enabled: projectId !== null,
  });
}

/** The documents uploaded to the case. */
export function useCaseDocuments(caseId: number) {
  return useQuery({
    queryKey: ["evaluador", "documents", caseId],
    queryFn: () => listCaseDocuments(caseId),
  });
}

/** What opening a simulation answered: the new case, the kernel's refusal (409), or 403. */
export type SimulationStart =
  | { ok: true; id: number }
  | { ok: false; kind: "rejected"; reason: string; legalSource: string | null }
  | { ok: false; kind: "forbidden" };

/**
 * Opens a simulation of the real expediente `replayCaseId` after its step `uptoSeq`
 * (`POST /api/simulations`). A 403 (only the evaluator may) resolves too; the client reports it
 * only in its error's "(HTTP 403)", so that is what is read. Any other failure throws.
 */
export async function startSimulation(
  replayCaseId: number,
  uptoSeq: number,
  idempotencyKey: string
): Promise<SimulationStart> {
  try {
    const outcome = await postSimulation(replayCaseId, uptoSeq, idempotencyKey);
    if (outcome.ok) return { ok: true, id: outcome.simulation.id };
    const { reason, legal_source } = outcome.rejected;
    return { ok: false, kind: "rejected", reason, legalSource: legal_source };
  } catch (error) {
    if (error instanceof Error && error.message.includes("(HTTP 403)")) {
      return { ok: false, kind: "forbidden" };
    }
    throw error;
  }
}
