// The one place the frontend talks HTTP. Paths and payloads are typed from the backend's
// OpenAPI schema (schema.gen.ts, regenerated with `npm run gen:api`), so a backend change that
// breaks the contract fails `npm run typecheck` instead of failing at runtime.
import createClient from "openapi-fetch";

import type { components, operations, paths } from "./schema.gen";
import { fitName } from "./uploadName";

export type Item = components["schemas"]["ItemOut"];
export type Me = components["schemas"]["MeOut"];
export type AuthConfig =
  | components["schemas"]["CognitoAuthConfig"]
  | components["schemas"]["DevAuthConfig"]
  | components["schemas"]["DisabledAuthConfig"];

// The page's own origin: the same address as "/" in a browser, and an absolute URL, which the
// Request of Node's fetch (tests) requires.
export const api = createClient<paths>({ baseUrl: window.location.origin });

// ADR-0029: every request carries the signed-in user's access token, when there is one. The auth
// feature sets the source once it knows how this deploy signs people in.
let accessToken: () => Promise<string | null> = () => Promise.resolve(null);

export function setAccessTokenSource(source: () => Promise<string | null>): void {
  accessToken = source;
}

api.use({
  async onRequest({ request }) {
    const token = await accessToken();
    if (token !== null) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
});

export async function getAuthConfig(): Promise<AuthConfig> {
  const { data } = await api.GET("/api/auth/config");
  if (data === undefined) throw new Error("Could not load the sign-in configuration");
  return data;
}

export async function getMe(): Promise<Me> {
  const { data } = await api.GET("/api/me");
  if (data === undefined) throw new Error("Not signed in");
  return data;
}

export async function listItems(limit = 20): Promise<Item[]> {
  const { data } = await api.GET("/api/items", { params: { query: { limit } } });
  if (data === undefined) throw new Error("Could not load items");
  return data;
}

export async function createItem(name: string): Promise<Item> {
  const { data } = await api.POST("/api/items", { body: { name } });
  if (data === undefined) throw new Error("Could not create the item");
  return data;
}

export type Case = components["schemas"]["CaseOut"];
export type CaseEventRequest = components["schemas"]["CaseEventIn"];
export type StepRejected = components["schemas"]["StepRejectedOut"];

/** A case's state, its history, and (with `actor`) the events that actor may fire now. */
export async function getCase(caseId: number, actor?: CaseEventRequest["actor"]): Promise<Case> {
  const { data, error } = await api.GET("/api/cases/{case_id}", {
    params: { path: { case_id: caseId }, query: actor ? { actor } : {} },
  });
  if (error !== undefined || data === undefined)
    throw new Error(`Could not load case ${String(caseId)}`);
  return data;
}

/** A fresh idempotency key for one step; reuse it, unchanged, when retrying that same step. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/**
 * One kernel step. A 409 (the kernel rejects it, the case changed, or the key was used for another
 * step) resolves to the reason and the legal source; any other failure throws with its status.
 */
export async function applyCaseEvent(
  caseId: number,
  request: CaseEventRequest
): Promise<{ ok: true; case: Case } | { ok: false; rejected: StepRejected }> {
  const { data, error, response } = await api.POST("/api/cases/{case_id}/events", {
    params: { path: { case_id: caseId } },
    body: request,
  });
  if (response.status === 409 && error !== undefined && "reason" in error) {
    return { ok: false, rejected: error };
  }
  if (data === undefined) {
    throw new Error(
      `Could not apply ${request.event} to case ${String(caseId)} (HTTP ${String(response.status)})`
    );
  }
  return { ok: true, case: data };
}

export type Simulation = components["schemas"]["SimulationOut"];
export type SimulationRejected = components["schemas"]["SimulationRejectedOut"];

/**
 * Open a new simulation at a real expediente's state after its step `uptoSeq`. `idempotencyKey` is
 * one per click intent (`newIdempotencyKey`): a retry with it returns the simulation already opened.
 * A 409 (the kernel refuses one of its steps; nothing is opened) resolves to the step, the reason and
 * the legal source; any other failure throws with its status.
 */
export async function startSimulation(
  replayCaseId: number,
  uptoSeq: number,
  idempotencyKey: string
): Promise<{ ok: true; simulation: Simulation } | { ok: false; rejected: SimulationRejected }> {
  const { data, error, response } = await api.POST("/api/simulations", {
    body: { replay_case_id: replayCaseId, upto_seq: uptoSeq, idempotency_key: idempotencyKey },
  });
  if (response.status === 409 && error !== undefined && "step" in error) {
    return { ok: false, rejected: error };
  }
  if (data === undefined) {
    throw new Error(
      `Could not start a simulation from case ${String(replayCaseId)} (HTTP ${String(response.status)})`
    );
  }
  return { ok: true, simulation: data };
}

export type Project = components["schemas"]["ProjectOut"];
export type MapProjects = components["schemas"]["MapProjectsOut"];
export type MapProject = components["schemas"]["MapProjectOut"];

/** A box on the map, in degrees (WGS84): west < east, south < north. */
export interface Box {
  west: number;
  south: number;
  east: number;
  north: number;
}

/** The projects inside the box, one point each, and whether the API's limit cut the list (HIF-131). */
export async function listMapProjects(box: Box): Promise<MapProjects> {
  const { data } = await api.GET("/api/map/projects", { params: { query: { ...box } } });
  // Test data, not error: a failure with an empty body (a proxy with no API behind it) has an
  // empty, falsy error.
  if (data === undefined) throw new Error("No se pudieron cargar los proyectos del mapa.");
  return data;
}

/** One project with its expedientes, comunas and regions (HIF-81). */
export async function getProject(id: number): Promise<Project> {
  const { data, response } = await api.GET("/api/projects/{project_id}", {
    params: { path: { project_id: id } },
  });
  // A 404 (the id no longer names a project) and any other failure come back with no data.
  if (data === undefined) {
    throw new Error(
      response.status === 404 ? "Este proyecto ya no existe." : "No se pudo cargar el proyecto."
    );
  }
  return data;
}

export type Icsara = components["schemas"]["IcsaraOut"];
export type CaseDocument = components["schemas"]["CaseDocumentOut"];
export type CaseDocumentKind = CaseDocument["kind"];

/** Every ICSARA of the case, newest first, each with its observations (HIF-142). */
export async function listCaseIcsaras(caseId: number): Promise<Icsara[]> {
  const { data } = await api.GET("/api/cases/{case_id}/icsara", {
    params: { path: { case_id: caseId } },
  });
  if (data === undefined) throw new Error("No se pudieron cargar las observaciones del ICSARA.");
  return data;
}

export type IcsaraAnswer = components["schemas"]["AnswerOut"];

/**
 * The titular's answers to one of the case's ICSARAs (HIF-213); unanswered observations are absent.
 * The titular and the evaluador may read them. A failure throws with its status, e.g. "(HTTP 403)".
 */
export async function listIcsaraAnswers(caseId: number, icsaraId: number): Promise<IcsaraAnswer[]> {
  const { data, response } = await api.GET("/api/cases/{case_id}/icsara/{icsara_id}/answers", {
    params: { path: { case_id: caseId, icsara_id: icsaraId } },
  });
  if (data === undefined) {
    throw new Error(
      `No se pudieron cargar las respuestas al ICSARA (HTTP ${String(response.status)})`
    );
  }
  return data.answers;
}

/**
 * Save the titular's answer to one observation, replacing any earlier one; blank text clears it.
 * Returns every answer to the ICSARA, as the read does. Only the titular may (403); a real
 * expediente is read-only (409).
 */
export async function saveIcsaraAnswer(
  caseId: number,
  icsaraId: number,
  observationId: number,
  text: string
): Promise<IcsaraAnswer[]> {
  const { data, response } = await api.PUT(
    "/api/cases/{case_id}/icsara/{icsara_id}/answers/{observation_id}",
    {
      params: { path: { case_id: caseId, icsara_id: icsaraId, observation_id: observationId } },
      body: { text },
    }
  );
  if (data === undefined) {
    throw new Error(`No se pudo guardar la respuesta (HTTP ${String(response.status)})`);
  }
  return data.answers;
}

/** The documents uploaded to the case through the platform, newest first (HIF-142). */
export async function listCaseDocuments(caseId: number): Promise<CaseDocument[]> {
  const { data } = await api.GET("/api/cases/{case_id}/documents", {
    params: { path: { case_id: caseId } },
  });
  if (data === undefined) throw new Error("No se pudieron cargar los documentos del caso.");
  return data;
}

const UPLOAD_ERRORS: Record<number, string> = {
  404: "Este caso ya no existe.",
  413: "El archivo pesa más de 200 MB.",
  415: "El archivo no es un PDF.",
  422: "El archivo está vacío.",
  503: "El almacenamiento de documentos no está disponible.",
};

/** Upload one PDF to the case; the body is the file itself. It never moves the case (HIF-142). */
export async function uploadCaseDocument(
  caseId: number,
  file: Blob,
  name: string,
  kind: CaseDocumentKind
): Promise<CaseDocument> {
  const { data, response } = await api.POST("/api/cases/{case_id}/documents", {
    params: { path: { case_id: caseId }, query: { name: fitName(name), kind } },
    // The schema types a binary body as a string; the file itself is what is sent.
    body: "",
    bodySerializer: () => file,
    headers: { "Content-Type": "application/pdf" },
  });
  if (data === undefined) {
    throw new Error(UPLOAD_ERRORS[response.status] ?? "No se pudo subir el documento.");
  }
  return data;
}

export type CaseSummary = components["schemas"]["CaseSummaryOut"];

export type CaseFilters = NonNullable<operations["listCases"]["parameters"]["query"]>;

/**
 * Cases, newest step first (HIF-139). `actor`: only those where that actor has a move from the
 * current state, what is waiting on them; `seia_id`, `project_id` and `mode` narrow to one
 * expediente, one project or one kind of run. `limit` defaults to 50.
 */
export async function listCases(filters: CaseFilters): Promise<CaseSummary[]> {
  const { data } = await api.GET("/api/cases", { params: { query: { limit: 50, ...filters } } });
  if (data === undefined) throw new Error("No se pudieron cargar los casos.");
  return data;
}

// Notifications (HIF-117/119): the signed-in user's inbox, follows and profile.
export type Notice = components["schemas"]["NotificationOut"];

export async function syncProfile(): Promise<void> {
  const { response } = await api.PUT("/api/me/profile");
  if (!response.ok) throw new Error("Could not sync the profile");
}

export async function listNotices(limit = 30): Promise<Notice[]> {
  const { data } = await api.GET("/api/notifications", { params: { query: { limit } } });
  if (data === undefined) throw new Error("Could not load notifications");
  return data;
}

export async function unreadCount(): Promise<number> {
  const { data } = await api.GET("/api/notifications/unread-count");
  if (data === undefined) throw new Error("Could not load the unread count");
  return data.unread;
}

export async function markNoticeRead(id: number): Promise<void> {
  const { response } = await api.POST("/api/notifications/{notice_id}/read", {
    params: { path: { notice_id: id } },
  });
  if (!response.ok) throw new Error("Could not mark the notice read");
}

export async function markAllNoticesRead(): Promise<void> {
  const { response } = await api.POST("/api/notifications/read-all");
  if (!response.ok) throw new Error("Could not mark the notices read");
}

export async function isFollowingCase(caseId: number): Promise<boolean> {
  const { data } = await api.GET("/api/cases/{case_id}/follow", {
    params: { path: { case_id: caseId } },
  });
  if (data === undefined) throw new Error("Could not load the follow state");
  return data.following;
}

export async function setFollowingCase(caseId: number, following: boolean): Promise<void> {
  const params = { params: { path: { case_id: caseId } } };
  const { response } = following
    ? await api.PUT("/api/cases/{case_id}/follow", params)
    : await api.DELETE("/api/cases/{case_id}/follow", params);
  if (!response.ok) throw new Error("Could not change the follow state");
}

export type SimilaresResult = components["schemas"]["SimilaresResultOut"];
export type Similar = components["schemas"]["SimilarOut"];
export type Expediente = components["schemas"]["ExpedientePackOut"];
export type UnifiedHito = components["schemas"]["UnifiedHitoOut"];
export type CatalogEntry = components["schemas"]["CatalogEntryOut"];
export type Citation = components["schemas"]["CitationOut"];
export type CitedNumber = components["schemas"]["CitedNumberOut"];
export type Prediction = components["schemas"]["PredictionOut"];
export type Coverage = components["schemas"]["CoverageOut"];

// What the consulta form collects. Optional fields are absent from the query when empty.
export interface SimilaresQuery {
  lon: number;
  lat: number;
  letraTipologia: string;
  comuna?: string;
  inversionUs?: number;
}

export async function listSimilares(query: SimilaresQuery): Promise<SimilaresResult> {
  const { data } = await api.GET("/api/similares", {
    params: {
      query: {
        lon: query.lon,
        lat: query.lat,
        letra_tipologia: query.letraTipologia,
        comuna: query.comuna ?? null,
        inversion_us: query.inversionUs ?? null,
      },
    },
  });
  // A failure with an empty body comes back with an undefined error too (J-21): test the data.
  if (data === undefined) throw new Error("No se pudo cargar el informe de proyectos similares");
  return data;
}

export type ExpedienteFicha = components["schemas"]["ExpedienteFichaOut"];

/**
 * One expediente's ficha (HIF-51): what the inventory carries, plus the mined pack — full
 * actuaciones and observaciones — only for the expedientes we have actually mined. `pack`
 * is `null` for the rest, never an invented history.
 */
export async function getExpediente(seiaId: number): Promise<ExpedienteFicha> {
  let answer;
  try {
    answer = await api.GET("/api/expedientes/{seia_id}", {
      params: { path: { seia_id: seiaId } },
    });
  } catch (error: unknown) {
    // fetch rejects with a TypeError only when no answer came back at all: never call that a
    // missing expediente. Anything else (an unreadable body, an abort) keeps its own error.
    if (!(error instanceof TypeError)) throw error;
    throw new Error("No pudimos conectar con la plataforma. Revisa tu conexión y reintenta.", {
      cause: error,
    });
  }
  const { data, response } = answer;
  if (data === undefined) {
    throw new Error(
      response.status === 404
        ? "Este expediente no está cargado en la plataforma."
        : "No se pudo cargar el expediente."
    );
  }
  return data;
}

export type ExpedienteFetch = components["schemas"]["ExpedienteFetchOut"];

/** Put a failed or blocked fetch of the expediente's document index back in the queue (HIF-228). */
export async function retryExpedienteFetch(seiaId: number): Promise<ExpedienteFetch> {
  const { data } = await api.POST("/api/expedientes/{seia_id}/fetch", {
    params: { path: { seia_id: seiaId } },
  });
  if (data === undefined) throw new Error("No se pudo reintentar la descarga del expediente.");
  return data;
}
