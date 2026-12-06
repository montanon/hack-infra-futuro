// Who the evaluator acts as in the kernel. HIF-139 adds the one useRole in app/ (role from the
// Cognito groups) and gates the screen list by it; until then the evaluator is the SEA, and tests
// mock this hook to act as an agency.
import type { CaseEventRequest } from "@/api/client";

/** The kernel actors an evaluator can be: the SEA or a sectoral agency (OAECA). */
export type EvaluatorActor = Extract<CaseEventRequest["actor"], "sea" | "oaeca">;

export function useEvaluatorActor(): EvaluatorActor {
  return "sea";
}
