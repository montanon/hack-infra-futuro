// Live review of one DIA chapter field against a comparable project's first ICSARA (HIF-246).
// Typed from the OpenAPI schema like client.ts; kept in its own file so client.ts stays small.
import { api } from "./client";
import type { components } from "./schema.gen";

export type FieldReviewTheme = components["schemas"]["FieldReviewIn"]["theme"];
export type FieldReview = components["schemas"]["FieldReviewOut"];
export type FieldReviewFinding = components["schemas"]["FieldFindingOut"];

/**
 * What the SEA asked a comparable project in this chapter, and whether `text` answers it.
 * `model` is null and `findings` empty when the precedent has nothing for the chapter (no model
 * call). Throws a Spanish message on any failure (502/503: the model failed or is not set up).
 */
export async function reviewField(theme: FieldReviewTheme, text: string): Promise<FieldReview> {
  const { data, response } = await api.POST("/api/precedentes/revision-campo", {
    body: { theme, text },
  });
  if (data === undefined) {
    throw new Error(
      response.status === 502 || response.status === 503
        ? "El agente no está disponible ahora. Reintenta en un momento."
        : "No se pudo revisar el texto."
    );
  }
  return data;
}
