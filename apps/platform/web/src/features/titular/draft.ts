// The titular's answers to an ICSARA, one per observation. They are saved on the server (HIF-213,
// data.ts's useIcsaraAnswers); before that this browser kept them, and an old draft found here is
// moved to the server once (then forgotten). Filing the Adenda does not clear them: they are the
// record of what was answered, and a new ICSARA has its own (keyed by its id).
import { useCallback, useMemo, useState } from "react";

/** Answer text by observation id. */
export type Answers = Record<string, string>;

/** Where one ICSARA's answers live. */
export interface AnswerStore {
  load: () => Answers;
  save: (answers: Answers) => void;
}

const keyOf = (caseId: number, icsaraId: number) =>
  `hif.titular.adenda.${String(caseId)}.${String(icsaraId)}`;

/** The answers to one case's ICSARA as this browser kept them before HIF-213 (localStorage). */
export function localAnswerStore(caseId: number, icsaraId: number): AnswerStore {
  const key = keyOf(caseId, icsaraId);
  return {
    load: () => {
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
    },
    save: (answers) => {
      try {
        window.localStorage.setItem(key, JSON.stringify(answers));
      } catch {
        // storage full or blocked: the answers live on in memory for this visit
      }
    },
  };
}

/** Forget the answers this browser kept for one case's ICSARA, once the server has them. */
export function forgetLocalAnswers(caseId: number, icsaraId: number): void {
  try {
    window.localStorage.removeItem(keyOf(caseId, icsaraId));
  } catch {
    // storage blocked: nothing was kept there either
  }
}

/** The answers in `store`, and a setter that saves each change there. */
export function useAnswers(store: AnswerStore) {
  const [answers, setAnswers] = useState<Answers>(store.load);

  const setAnswer = useCallback(
    (observationId: number, text: string) => {
      setAnswers((current) => {
        const next = { ...current, [String(observationId)]: text };
        store.save(next);
        return next;
      });
    },
    [store]
  );

  return { answers, setAnswer };
}

/**
 * Only for the unmounted `IcsaraAnswer.tsx`, which this change replaces: delete both together
 * (a local hook refused the `rm`). The workspace never clears answers.
 */
export function useAnswersDraft(caseId: number, icsaraId: number) {
  const store = useMemo(() => localAnswerStore(caseId, icsaraId), [caseId, icsaraId]);
  return { ...useAnswers(store), clear: () => undefined };
}

/** Whether the observation has a non-blank answer. */
export const isAnswered = (answers: Answers, observationId: number) =>
  (answers[String(observationId)] ?? "").trim() !== "";

/** How many of the observations have a non-blank answer. */
export function answeredCount(answers: Answers, observationIds: number[]): number {
  return observationIds.filter((id) => isAnswered(answers, id)).length;
}
