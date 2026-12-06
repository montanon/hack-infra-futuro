// The case page's data. app/ may not call src/api itself (ADR-0021: only a feature's data code
// does), so the calls come in as loaders, from the role's feature data, and are cached here.
import { useQuery } from "@hif/web/query";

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

const key = (...parts: (string | number | null)[]) => ["case-frame", ...parts] as const;

/** Everything the frame shows about case `caseId`; the project loads once the case names it. */
export function useCaseFrameData(caseId: number, loaders: CaseFrameLoaders) {
  const caseQuery = useQuery({
    // The case id before the viewer, so invalidating ["case-frame", "case", id] refreshes every role's copy.
    queryKey: key("case", caseId, loaders.viewer ?? null),
    queryFn: () => loaders.getCase(caseId),
  });
  const participation = useQuery({
    queryKey: key("participation", caseId),
    queryFn: () => loaders.getParticipation(caseId),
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
  });
  return { case: caseQuery, participation, project, documents };
}
