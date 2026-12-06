// The titular's answers to an ICSARA, one per observation. The server keeps them (HIF-213,
// icsara/useServerAnswers.ts); this browser keeps a copy of every edit too, so a failed save loses
// nothing and a draft the server lacks is sent on the next visit. Filing the Adenda does not clear
// them: they are the record of what was answered, and a new ICSARA has its own (keyed by its id).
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

/** The longest answer the server takes, in characters. */
export const MAX_ANSWER = 20_000;

/** The answers to one case's ICSARA as this browser keeps them (localStorage). */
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

/**
 * The observations whose latest edit in this browser the server has not confirmed yet (a save
 * that failed or never left). Their kept text is newer than the server's and is sent on load.
 */
export interface UnsentStore {
  load: () => Set<string>;
  mark: (observationId: string) => void;
  clear: (observationId: string) => void;
}

/** The unsent marks of one case's ICSARA as this browser keeps them (localStorage). */
export function localUnsentStore(caseId: number, icsaraId: number): UnsentStore {
  const key = `${keyOf(caseId, icsaraId)}.unsent`;
  const load = () => {
    try {
      const parsed: unknown = JSON.parse(window.localStorage.getItem(key) ?? "[]");
      return new Set(
        Array.isArray(parsed) ? parsed.filter((id): id is string => typeof id === "string") : []
      );
    } catch {
      return new Set<string>(); // storage blocked or corrupt: nothing is known to be unsent
    }
  };
  const write = (ids: Set<string>) => {
    try {
      window.localStorage.setItem(key, JSON.stringify([...ids]));
    } catch {
      // storage full or blocked: the marks live on in memory for this visit
    }
  };
  return {
    load,
    mark: (id) => {
      write(load().add(id));
    },
    clear: (id) => {
      const ids = load();
      if (ids.delete(id)) write(ids);
    },
  };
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
