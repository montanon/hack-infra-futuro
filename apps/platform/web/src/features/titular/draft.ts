// The titular's answers to an ICSARA, one per observation, kept as a draft in this browser until
// the Adenda is filed (HIF-142: no table stores them yet). A reload keeps what was written.
import { useCallback, useState } from "react";

/** Answer text by observation id. */
export type Answers = Record<string, string>;

const keyOf = (caseId: number, icsaraId: number) =>
  `hif.titular.adenda.${String(caseId)}.${String(icsaraId)}`;

function read(key: string): Answers {
  try {
    const raw = window.localStorage.getItem(key);
    if (raw === null) return {};
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null) return {};
    return Object.fromEntries(
      Object.entries(parsed).filter(
        (entry): entry is [string, string] => typeof entry[1] === "string"
      )
    );
  } catch {
    return {}; // storage blocked or a corrupt draft: start over rather than fail the screen
  }
}

function write(key: string, answers: Answers) {
  try {
    window.localStorage.setItem(key, JSON.stringify(answers));
  } catch {
    // storage full or blocked: the draft lives on in memory for this visit
  }
}

export function useAnswersDraft(caseId: number, icsaraId: number) {
  const key = keyOf(caseId, icsaraId);
  const [answers, setAnswers] = useState<Answers>(() => read(key));

  const setAnswer = useCallback(
    (observationId: number, text: string) => {
      setAnswers((current) => {
        const next = { ...current, [String(observationId)]: text };
        write(key, next);
        return next;
      });
    },
    [key]
  );

  const clear = useCallback(() => {
    try {
      window.localStorage.removeItem(key);
    } catch {
      // storage blocked: nothing was kept there
    }
    setAnswers({});
  }, [key]);

  return { answers, setAnswer, clear };
}

/** How many of the observations have a non-blank answer. */
export function answeredCount(answers: Answers, observationIds: number[]): number {
  return observationIds.filter((id) => (answers[String(id)] ?? "").trim() !== "").length;
}
