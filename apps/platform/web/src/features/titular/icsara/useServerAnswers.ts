// One ICSARA's answers as the titular types them: shown at once, kept in this browser, and saved
// on the server a pause later (HIF-213).
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useSaveAnswer, useSavedAnswers, type AnswerSaved, type IcsaraAnswer } from "../data";
import { localAnswerStore, localUnsentStore, type Answers } from "../draft";

/** How long typing must pause before an answer is saved: one request per pause, not per key. */
export const SAVE_DELAY_MS = 600;

/**
 * Where the typed answers stand: nothing typed yet, waiting or sending, all saved, a failed save
 * (retry sends it again), an answer the server refused as too long, or answers the server no longer
 * takes (the case does not await the Adenda: retrying would not help).
 */
export type SaveState = "idle" | "saving" | "saved" | "error" | "tooLong" | "closed";

export const byObservation = (list: readonly IcsaraAnswer[]): Answers =>
  Object.fromEntries(list.map((a) => [String(a.observation_id), a.text]));

/**
 * Send every unsent answer, one at a time, stopping at the first failure or when the server says
 * the answers are closed. An answer typed again while its save was on its way stays unsent. Says
 * whether one failed, whether the answers are closed, and which the server refused as too long.
 */
async function sendAll(
  unsent: Map<number, string>,
  save: (observationId: number, text: string) => Promise<AnswerSaved>,
  confirmed: (observationId: number) => void
): Promise<{ failed: boolean; closed: boolean; refused: Set<number> }> {
  const refused = new Set<number>();
  for (const [id, text] of [...unsent]) {
    try {
      const outcome = await save(id, text);
      if (!outcome.ok && "closed" in outcome) return { failed: false, closed: true, refused };
      const latest = unsent.get(id) === text;
      if (latest) unsent.delete(id);
      if (!outcome.ok) refused.add(id);
      else if (latest) confirmed(id);
    } catch {
      return { failed: true, closed: false, refused };
    }
  }
  return { failed: false, closed: false, refused };
}

/**
 * The answers to show and a setter. Typed text always wins over what the server lists, so a
 * refetch never overwrites it. Each edit is also kept in this browser, marked unsent until the
 * server confirms it; a kept draft that is marked unsent, or that the server lacks, is shown and
 * sent once, when the saved answers first load. Until they load
 * nothing is sent; if they cannot load, the browser's copy shows instead. With `writable` false
 * (a real expediente) nothing is sent or kept.
 */
export function useServerAnswers(caseId: number, icsaraId: number, writable: boolean) {
  const saved = useSavedAnswers(caseId, icsaraId);
  const save = useSaveAnswer(caseId, icsaraId);
  const local = useMemo(() => localAnswerStore(caseId, icsaraId), [caseId, icsaraId]);
  const marks = useMemo(() => localUnsentStore(caseId, icsaraId), [caseId, icsaraId]);
  const [draft] = useState(local.load);
  const [marked] = useState(marks.load);
  const [typed, setTyped] = useState<Answers>({});
  const [state, setState] = useState<SaveState>("idle");
  const [tooLong, setTooLong] = useState<ReadonlySet<number>>(new Set());
  const unsent = useRef(new Map<number, string>());
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const sending = useRef(false);
  const draftPushed = useRef(false);
  // The timer calls the latest flush through this, so flush can schedule itself again.
  const flushRef = useRef<() => Promise<void>>(() => Promise.resolve());

  const schedule = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => void flushRef.current(), SAVE_DELAY_MS);
  }, []);

  const flush = useCallback(async () => {
    clearTimeout(timer.current);
    if (sending.current || unsent.current.size === 0) return;
    sending.current = true;
    setState("saving");
    const { failed, closed, refused } = await sendAll(unsent.current, save, (id) => {
      marks.clear(String(id));
    });
    sending.current = false;
    if (refused.size > 0) setTooLong((current) => new Set([...current, ...refused]));
    if (closed) setState("closed");
    else if (failed) setState("error");
    else if (unsent.current.size > 0) schedule();
    else setState(refused.size > 0 ? "tooLong" : "saved");
  }, [save, schedule, marks]);
  useEffect(() => {
    flushRef.current = flush;
  }, [flush]);

  const setAnswer = useCallback(
    (observationId: number, text: string) => {
      setTyped((current) => ({ ...current, [String(observationId)]: text }));
      if (!writable) return;
      local.save({ ...local.load(), [String(observationId)]: text });
      marks.mark(String(observationId));
      setTooLong((current) => {
        if (!current.has(observationId)) return current;
        const next = new Set(current);
        next.delete(observationId);
        return next;
      });
      unsent.current.set(observationId, text);
      setState("saving");
      schedule();
    },
    [schedule, local, marks, writable]
  );

  // A draft this browser kept that the server never confirmed (marked unsent) or lacks (kept
  // before the marks existed): shown, and sent once when the saved answers first load. An
  // unmarked draft that differs from a saved answer is older than it and stays unsent.
  const missing = useMemo<Answers>(() => {
    if (!writable || saved.data === undefined) return {};
    const onServer = new Set(saved.data.map((a) => String(a.observation_id)));
    return Object.fromEntries(
      Object.entries(draft).filter(
        ([id, text]) => marked.has(id) || (text.trim() !== "" && !onServer.has(id))
      )
    );
  }, [writable, saved.data, draft, marked]);
  useEffect(() => {
    if (!writable || saved.data === undefined || draftPushed.current) return;
    draftPushed.current = true;
    const entries = Object.entries(missing);
    if (entries.length === 0) return;
    for (const [id, text] of entries) unsent.current.set(Number(id), text);
    void flush();
  }, [writable, saved.data, missing, flush]);

  // Closing the workspace mid-pause still sends what was typed.
  useEffect(() => {
    const pending = unsent.current;
    return () => {
      if (pending.size > 0) void flush();
    };
  }, [flush]);

  const answers = useMemo(() => {
    const base = saved.data !== undefined ? byObservation(saved.data) : saved.isError ? draft : {};
    return { ...base, ...missing, ...typed };
  }, [saved.data, saved.isError, draft, missing, typed]);
  // Until the saved answers are read, typing could overwrite them unseen.
  const editable = writable && saved.data !== undefined;
  return { answers, setAnswer, state, tooLong, retry: flush, saved, editable };
}
