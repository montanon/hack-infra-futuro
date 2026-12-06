// Citizen participation over HTTP (HIF-140): a case's participation windows, and filing an
// observation. Typed from the OpenAPI schema like client.ts; kept in its own file so the role UIs
// built in parallel do not edit the same lines.
import { api } from "./client";
import type { components } from "./schema.gen";

export type CaseParticipation = components["schemas"]["CaseParticipationOut"];
export type ParticipationWindow = components["schemas"]["ParticipationWindowOut"];
export type Observation = components["schemas"]["ParticipationObservationOut"];

/** The case's project and its participation windows, each open, upcoming, closed or unscheduled. */
export async function getCaseParticipation(caseId: number): Promise<CaseParticipation> {
  const { data, response } = await api.GET("/api/cases/{case_id}/participation", {
    params: { path: { case_id: caseId } },
  });
  if (data === undefined) {
    throw new Error(
      response.status === 404
        ? "Este caso no existe."
        : "No se pudo cargar la participación ciudadana."
    );
  }
  return data;
}

export type SubmitResult =
  | { ok: true; observation: Observation }
  /** 409: the window closed (or has not opened) since the page loaded. */
  | { ok: false; reason: "not_open" };

/**
 * File an observation in a window. Retrying with the same `idempotencyKey` returns the first
 * observation instead of filing a second one. A refused window resolves; any other failure throws.
 */
export async function submitObservation(
  caseId: number,
  processId: number,
  text: string,
  idempotencyKey: string
): Promise<SubmitResult> {
  const { data, response } = await api.POST(
    "/api/cases/{case_id}/participation/{process_id}/observations",
    {
      params: { path: { case_id: caseId, process_id: processId } },
      body: { text, idempotency_key: idempotencyKey },
    }
  );
  if (data !== undefined) return { ok: true, observation: data };
  if (response.status === 409) return { ok: false, reason: "not_open" };
  throw new Error(failureMessage(response.status));
}

function failureMessage(status: number): string {
  switch (status) {
    case 401:
      return "Inicia sesión para enviar tu observación.";
    case 403:
      return "Confirma tu correo para enviar tu observación.";
    case 422:
      return "Revisa tu observación: debe tener entre 10 y 5000 caracteres.";
    default:
      return "No se pudo enviar tu observación. Inténtalo de nuevo.";
  }
}
