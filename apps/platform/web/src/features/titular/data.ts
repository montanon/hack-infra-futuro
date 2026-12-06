// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";
import { useRef } from "react";

import {
  applyCaseEvent,
  getCase,
  listCases,
  listCaseDocuments,
  listCaseIcsaras,
  newIdempotencyKey,
  uploadCaseDocument,
  type Case,
  type CaseDocumentKind,
  type CaseSummary,
  type StepRejected,
} from "@/api/client";

import type { CaseRow } from "./CaseList";

export type { Case, CaseDocument, Icsara } from "@/api/client";

/** This screen acts as the titular; the app shows it only to a signed-in titular (HIF-138). */
export const ACTOR = "titular" as const;

export const caseQuery = (caseId: number) =>
  queryOptions({
    queryKey: ["titular", "case", caseId],
    queryFn: () => getCase(caseId, ACTOR),
  });

export const icsarasQuery = (caseId: number) =>
  queryOptions({
    queryKey: ["titular", "icsara", caseId],
    queryFn: () => listCaseIcsaras(caseId),
  });

export const documentsQuery = (caseId: number) =>
  queryOptions({
    queryKey: ["titular", "documents", caseId],
    queryFn: () => listCaseDocuments(caseId),
  });

/** The list's row from the API's summary; the deadline shows only once the legal clock gives one. */
// HIF-139 reserves these two names for the legal clock; until it adds them they are absent.
type WithClock = CaseSummary & {
  next_deadline?: string | null;
  business_days_left?: number | null;
};

function toRow(summary: WithClock): CaseRow {
  const deadline = summary.next_deadline ?? null;
  return {
    id: summary.id,
    project: summary.project.name,
    state: summary.state,
    simulation: summary.mode === "simulation",
    imported: summary.imported,
    lastStepAt: summary.last_step_at,
    due:
      deadline === null
        ? null
        : { on: deadline, businessDaysLeft: summary.business_days_left ?? null },
  };
}

/**
 * The titular's own cases. No ownership model yet: imported SEIA projects are strangers' and a
 * replay is read-only history, so they are the live and simulated ones. A reset seeds a new
 * simulation beside the old one; the newest (highest id) is the current one, the same rule as
 * the vecino's card (HIF-155).
 */
function ownCases(cases: CaseSummary[]): CaseSummary[] {
  const mine = cases.filter((c) => !c.imported && c.mode !== "replay");
  const current = new Map<number, number>();
  for (const c of mine) {
    if (c.mode === "simulation" && !c.forked)
      current.set(c.project.id, Math.max(c.id, current.get(c.project.id) ?? 0));
  }
  return mine.filter((c) => c.mode !== "simulation" || current.get(c.project.id) === c.id);
}

export const myCasesQuery = queryOptions({
  queryKey: ["titular", "cases"],
  // By mode, so imported and replayed cases cannot fill the server's page of 50 newest.
  queryFn: async () => {
    const [live, simulated] = await Promise.all([
      listCases({ actor: ACTOR, mode: "live" }),
      listCases({ actor: ACTOR, mode: "simulation" }),
    ]);
    const newestStepFirst = [...live, ...simulated].sort((a, b) =>
      b.last_step_at.localeCompare(a.last_step_at)
    );
    return ownCases(newestStepFirst).map(toRow);
  },
});

export function useMyCases() {
  return useQuery(myCasesQuery);
}

export function useCase(caseId: number) {
  return useQuery(caseQuery(caseId));
}

export function useIcsaras(caseId: number) {
  return useQuery(icsarasQuery(caseId));
}

export function useDocuments(caseId: number) {
  return useQuery(documentsQuery(caseId));
}

export function useUploadDocument(caseId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ file, kind }: { file: File; kind: CaseDocumentKind }) =>
      uploadCaseDocument(caseId, file, file.name, kind),
    onSuccess: () => client.invalidateQueries({ queryKey: documentsQuery(caseId).queryKey }),
  });
}

export type FilingOutcome = { ok: true; case: Case } | { ok: false; rejected: StepRejected };

/** A fresh key for one filing; the form keeps it across retries of that same filing. */
export const newFilingKey = newIdempotencyKey;

/**
 * File the Adenda: upload its PDF to the case, then take the kernel step `file_adenda` as the
 * titular. The upload alone never moves the case; only the kernel step does (ADR-0018). A retry
 * with the same key returns the first outcome instead of filing twice, and does not send the PDF
 * again once it is stored.
 */
export function useFileAdenda(caseId: number) {
  const client = useQueryClient();
  const uploaded = useRef<{ file: File; key: string } | null>(null);
  return useMutation({
    mutationFn: async ({ file, key }: { file: File; key: string }): Promise<FilingOutcome> => {
      if (uploaded.current?.file !== file || uploaded.current.key !== key) {
        await uploadCaseDocument(caseId, file, file.name, "adenda");
        uploaded.current = { file, key };
      }
      try {
        return await applyCaseEvent(caseId, {
          event: "file_adenda",
          actor: ACTOR,
          idempotency_key: key,
        });
      } catch {
        throw new Error(
          "El PDF quedó subido, pero no se pudo registrar el paso. Si tu sesión expiró, vuelve a iniciarla."
        );
      }
    },
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: caseQuery(caseId).queryKey }),
        client.invalidateQueries({ queryKey: documentsQuery(caseId).queryKey }),
      ]),
  });
}

/**
 * Take one kernel step as the titular (HIF-213): withdraw, publish the extract, file a recurso. The
 * kernel decides; a refusal comes back with its reason and legal source. One key per move until it
 * is recorded, so a retry never takes the step twice.
 */
export function useTakeMove(caseId: number) {
  const client = useQueryClient();
  const keys = useRef(new Map<string, string>());
  return useMutation({
    mutationFn: (event: Case["enabled"][number]["event"]): Promise<FilingOutcome> => {
      const key = keys.current.get(event) ?? newIdempotencyKey();
      keys.current.set(event, key);
      return applyCaseEvent(caseId, { event, actor: ACTOR, idempotency_key: key });
    },
    onSuccess: (outcome, event) => {
      // A definitive answer, taken or refused, ends this attempt: only a failed request keeps its key.
      keys.current.delete(event);
      if (outcome.ok) client.setQueryData(caseQuery(caseId).queryKey, outcome.case);
      return client.invalidateQueries({ queryKey: caseQuery(caseId).queryKey });
    },
  });
}
