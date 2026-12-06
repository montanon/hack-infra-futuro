// Live review of one DIA chapter field against a comparable project's first ICSARA (HIF-246).
// Typed from the OpenAPI schema like client.ts; kept in its own file so client.ts stays small.
import { api } from "./client";
import type { components } from "./schema.gen";

export type FieldReviewTheme = components["schemas"]["FieldReviewIn"]["theme"];
export type FieldReviewProject = Pick<
  components["schemas"]["FieldReviewIn"],
  "tipologia" | "comuna" | "instrumento"
>;
export type FieldReview = components["schemas"]["FieldReviewOut"];
export type FieldReviewFinding = components["schemas"]["FieldFindingOut"];

export type FieldReviewReason = FieldReview["reason"];

function nonEmpty(value: string | null | undefined): string | undefined {
  const clean = value?.trim() ?? "";
  return clean === "" ? undefined : clean;
}

function buildBody(
  theme: FieldReviewTheme,
  text: string,
  project?: FieldReviewProject
): components["schemas"]["FieldReviewIn"] {
  if (project === undefined) return { theme, text };
  const body: components["schemas"]["FieldReviewIn"] = { theme, text };
  const tipologia = nonEmpty(project.tipologia);
  const comuna = nonEmpty(project.comuna);
  if (tipologia !== undefined) body.tipologia = tipologia;
  if (comuna !== undefined) body.comuna = comuna;
  if (project.instrumento !== undefined && project.instrumento !== null) {
    body.instrumento = project.instrumento;
  }
  return body;
}

/**
 * What the SEA asked a comparable project in this chapter, and whether `text` answers it.
 * `reason` is "sin_precedentes" (with empty `findings` and a null `model`) when no comparable
 * precedent has rows for the chapter; otherwise `findings` is never empty. Throws a Spanish
 * message on any failure (502/503: the model failed, returned nothing usable, or is not set up).
 */
export async function reviewField(
  theme: FieldReviewTheme,
  text: string,
  project?: FieldReviewProject
): Promise<FieldReview> {
  const { data, response } = await api.POST("/api/precedentes/revision-campo", {
    body: buildBody(theme, text, project),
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
