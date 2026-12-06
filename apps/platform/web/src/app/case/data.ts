// The case page's data. app/ may not call src/api itself (ADR-0021: only a feature's data code
// does), so the calls come in as loaders, from the role's feature data, and are cached here.
import { useQuery, useQueryClient } from "@hif/web/query";
import { useEffect, useRef } from "react";

import type { Case, CaseDocument, Project } from "@/api/client";
import type { CaseParticipation } from "@/api/participation";

/** The API calls the frame needs; each is the typed client's function of the same purpose. */
export interface CaseFrameLoaders {
  /**
   * Who reads the case ("vecino", "titular", "evaluador"): GET /cases/{id} answers each role with its
   * own enabled moves, so each role's copy is cached apart (the demo's role switch keeps the case).
   */
  viewer?: string;
  /** GET /cases/{id} */
  getCase: (caseId: number) => Promise<Case>;
  /** GET /cases/{id}/participation: the project's id and name, and the participation windows. */
  getParticipation: (caseId: number) => Promise<CaseParticipation>;
  /** GET /projects/{id} */
  getProject: (projectId: number) => Promise<Project>;
  /** GET /cases/{id}/documents */
  listDocuments: (caseId: number) => Promise<CaseDocument[]>;
}

/**
 * How often an open simulation re-reads itself. A live play (`make demo-live`, HIF-248) moves the case
 * from outside the page, so every role's screen follows it with no reload. A real expediente never moves.
 */
export const LIVE_MS = 2000;

const live = (data: Case | undefined): number | false =>
  data?.mode === "simulation" ? LIVE_MS : false;

/** A role's own query about the case (its key holds the case id), but never an answer form's draft. */
const followsCase = (caseId: number) => (query: { queryKey: readonly unknown[] }) =>
  query.queryKey[0] !== "case-frame" &&
  query.queryKey.includes(caseId) &&
  !query.queryKey.includes("answers");

const key = (...parts: (string | number | null)[]) => ["case-frame", ...parts] as const;

/**
 * What a live play changes, as one string: a step (the version), an uploaded file, an observation or a window's
 * status. Null until all three have loaded.
 */
function liveSignature(
  caseData: Case | undefined,
  documents: CaseDocument[] | undefined,
  participation: CaseParticipation | undefined
): string | null {
  if (caseData === undefined || documents === undefined || participation === undefined) return null;
  const windows = participation.windows.map(
    (w) => `${String(w.id)}:${w.status}:${String(w.observations)}`
  );
  return `${String(caseData.version)}|${String(documents.length)}|${windows.join(",")}`;
}

/** When the case moves, refresh the role's own views of it too (its ICSARAs, documents, participation tab). */
function useFollowLiveCase(
  caseId: number,
  caseData: Case | undefined,
  documents: CaseDocument[] | undefined,
  participation: CaseParticipation | undefined
): void {
  const client = useQueryClient();
  const now = liveSignature(caseData, documents, participation);
  const seen = useRef<string | null>(null);
  useEffect(() => {
    if (now === null) return;
    if (seen.current !== null && seen.current !== now) {
      void client.invalidateQueries({ predicate: followsCase(caseId) });
    }
    seen.current = now;
  }, [client, caseId, now]);
}

/** Everything the frame shows about case `caseId`; the project loads once the case names it. */
export function useCaseFrameData(caseId: number, loaders: CaseFrameLoaders) {
  const caseQuery = useQuery({
    // The case id before the viewer, so invalidating ["case-frame", "case", id] refreshes every role's copy.
    queryKey: key("case", caseId, loaders.viewer ?? null),
    queryFn: () => loaders.getCase(caseId),
    refetchInterval: (query) => live(query.state.data),
  });
  const mode = caseQuery.data?.mode;
  const participation = useQuery({
    queryKey: key("participation", caseId),
    queryFn: () => loaders.getParticipation(caseId),
    refetchInterval: mode === "simulation" ? LIVE_MS : false,
  });
  const projectId = participation.data?.project_id ?? null;
  const project = useQuery({
    queryKey: key("project", projectId),
    queryFn: () =>
      projectId === null
        ? Promise.reject(new Error("El caso no tiene proyecto."))
        : loaders.getProject(projectId),
    enabled: projectId !== null,
  });
  const documents = useQuery({
    queryKey: key("documents", caseId),
    queryFn: () => loaders.listDocuments(caseId),
    refetchInterval: mode === "simulation" ? LIVE_MS : false,
  });
  useFollowLiveCase(caseId, caseQuery.data, documents.data, participation.data);
  return { case: caseQuery, participation, project, documents };
}
