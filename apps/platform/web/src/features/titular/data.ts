// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";
import { useCallback, useRef } from "react";

import {
  applyCaseEvent,
  getCase,
  getProject,
  isFollowingCase,
  listCases,
  listCaseDocuments,
  listCaseIcsaras,
  listIcsaraAnswers,
  newIdempotencyKey,
  saveIcsaraAnswer,
  setFollowingCase,
  uploadCaseDocument,
  type Case,
  type CaseDocumentKind,
  type CaseSummary,
  type IcsaraAnswer,
  type StepRejected,
} from "@/api/client";
import { getCaseParticipation } from "@/api/participation";

export type { Case, CaseDocument, Icsara, IcsaraAnswer } from "@/api/client";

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

/**
 * The titular's own cases. No ownership model yet: imported SEIA projects are strangers' and a
 * replay is read-only history, so they are the live and simulated ones. A reset seeds a new
 * simulation beside the old one; the newest (highest id) is the current one, the same rule as
 * the vecino's card (HIF-155).
 */
/** A simulation forked from a real expediente (#262 adds `forked`); each one stays listed. */
const isFork = (c: CaseSummary) => c.forked;

export function ownCases(cases: CaseSummary[]): CaseSummary[] {
  const mine = cases.filter((c) => !c.imported && c.mode !== "replay");
  const current = new Map<number, number>();
  for (const c of mine) {
    if (c.mode === "simulation" && !isFork(c))
      current.set(c.project.id, Math.max(c.id, current.get(c.project.id) ?? 0));
  }
  return mine.filter(
    (c) => c.mode !== "simulation" || isFork(c) || current.get(c.project.id) === c.id
  );
}

/** The titular's own cases, newest step first: live and simulated, by mode so others' cannot fill the page. */
async function listOwnCases(limit?: number): Promise<CaseSummary[]> {
  const [live, simulated] = await Promise.all([
    listCases({ actor: ACTOR, mode: "live", ...(limit === undefined ? {} : { limit }) }),
    listCases({ actor: ACTOR, mode: "simulation", ...(limit === undefined ? {} : { limit }) }),
  ]);
  return ownCases(
    [...live, ...simulated].sort((a, b) => b.last_step_at.localeCompare(a.last_step_at))
  );
}

/**
 * The API calls the shared workspace (app/workspace) lists the titular's projects with. The list
 * keeps only the titular's own cases, whatever filters it is asked with.
 */
export const workspaceSource = {
  listCases: (filters: { limit?: number }) => listOwnCases(filters.limit),
  getCase: (caseId: number) => getCase(caseId, ACTOR),
  isFollowing: (caseId: number) => isFollowingCase(caseId),
  setFollowing: (caseId: number, following: boolean) => setFollowingCase(caseId, following),
};

/** The API calls the shared case page (app/case) loads its frame with; the case as the titular sees it. */
export const frameLoaders = {
  viewer: "titular",
  getCase: (caseId: number) => getCase(caseId, ACTOR),
  getParticipation: (caseId: number) => getCaseParticipation(caseId),
  getProject: (projectId: number) => getProject(projectId),
  listDocuments: (caseId: number) => listCaseDocuments(caseId),
};

/** The case page's frame caches the case under its own key (app/case/data.ts): refresh it too. */
const frameCaseKey = (caseId: number) => ["case-frame", "case", caseId] as const;

/** The expediente's page on e-SEIA, where the ICSARA's official text is: null when unknown. */
export function useExpedienteUrl(caseId: number): string | null {
  const found = useQuery({
    queryKey: ["titular", "expediente-url", caseId],
    queryFn: async () => {
      const participation = await getCaseParticipation(caseId);
      if (participation.project_id === null) return null;
      const project = await getProject(participation.project_id);
      const own = project.expedientes.find((e) => e.name === participation.expediente_name);
      return (own ?? project.expedientes.find((e) => e.url !== null))?.url ?? null;
    },
  });
  return found.data ?? null;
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
        client.invalidateQueries({ queryKey: frameCaseKey(caseId) }),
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
      return Promise.all([
        client.invalidateQueries({ queryKey: caseQuery(caseId).queryKey }),
        client.invalidateQueries({ queryKey: frameCaseKey(caseId) }),
      ]);
    },
  });
}

export const answersQuery = (caseId: number, icsaraId: number) =>
  queryOptions({
    queryKey: ["titular", "answers", caseId, icsaraId],
    queryFn: () => listIcsaraAnswers(caseId, icsaraId),
  });

/** The answers saved on the server for one ICSARA, as the server lists them. */
export function useSavedAnswers(caseId: number, icsaraId: number) {
  return useQuery(answersQuery(caseId, icsaraId));
}

/** What saving one answer came to: every answer now saved, or a text over the server's limit. */
export type AnswerSaved =
  | { ok: true; answers: IcsaraAnswer[] }
  | { ok: false; tooLong: true }
  | { ok: false; closed: true };

/**
 * Save the titular's answer to one observation; blank text clears it. The server's list replaces
 * the cached one. A 422 (over 20.000 characters) resolves, and so does a 409 (the case no longer
 * awaits the Adenda, or is a real expediente: the answers are closed); any other failure throws.
 */
export function useSaveAnswer(caseId: number, icsaraId: number) {
  const client = useQueryClient();
  return useCallback(
    async (observationId: number, text: string): Promise<AnswerSaved> => {
      try {
        const answers = await saveIcsaraAnswer(caseId, icsaraId, observationId, text);
        client.setQueryData(answersQuery(caseId, icsaraId).queryKey, answers);
        return { ok: true, answers };
      } catch (error) {
        if (error instanceof Error && error.message.includes("(HTTP 422)")) {
          return { ok: false, tooLong: true };
        }
        if (error instanceof Error && error.message.includes("(HTTP 409)")) {
          return { ok: false, closed: true };
        }
        throw error;
      }
    },
    [client, caseId, icsaraId]
  );
}
