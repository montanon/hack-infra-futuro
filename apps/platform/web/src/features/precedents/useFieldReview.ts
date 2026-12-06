// The review queue of "Nuevo ingreso" (HIF-246): fields are reviewed one after another, each
// with a short spinner whose line steps through what the agent does, so "Revisar todo" cascades
// down the form. A zero duration (reduced motion) resolves at once. The queue itself is plain
// TypeScript; the hook only mirrors its state into React.
import { useCallback, useEffect, useState } from "react";

export interface ReviewJob {
  id: string;
  /** The text being reviewed; the result belongs to this exact text. */
  text: string;
  durationMs: number;
  /** How many spinner lines the job cycles through (at least 1). */
  steps: number;
  /** Async work (a live review); the job ends when both it and the duration are over. */
  work?: () => Promise<void>;
}

export interface QueueState {
  /** The field under review and which spinner line it shows. */
  active: { id: string; step: number } | null;
  /** Fields waiting their turn. */
  pending: readonly string[];
  /** The text each field was last reviewed with. */
  reviewed: Readonly<Record<string, string>>;
}

export const INITIAL_QUEUE: QueueState = { active: null, pending: [], reviewed: {} };

export interface ReviewQueue {
  enqueue: (jobs: ReviewJob[]) => void;
  /** Stop timers (unmount); the queue can be used again afterwards. */
  stop: () => void;
}

export function createReviewQueue(onChange: (state: QueueState) => void): ReviewQueue {
  let state = INITIAL_QUEUE;
  let jobs: ReviewJob[] = [];
  let timers: ReturnType<typeof setTimeout>[] = [];
  // Bumped by stop(), so work that settles after an unmount does not touch the queue.
  let generation = 0;

  const set = (next: QueueState) => {
    state = next;
    onChange(state);
  };
  const pendingIds = () => jobs.map((j) => j.id);

  const finish = (job: ReviewJob) => {
    timers = [];
    set({
      active: null,
      pending: pendingIds(),
      reviewed: { ...state.reviewed, [job.id]: job.text },
    });
    pump();
  };

  function pump(): void {
    if (state.active !== null) return;
    const job = jobs.shift();
    if (job === undefined) return;
    if (job.durationMs <= 0 && job.work === undefined) {
      finish(job);
      return;
    }
    set({ ...state, active: { id: job.id, step: 0 }, pending: pendingIds() });
    const steps = Math.max(1, job.steps);
    const stepMs = job.durationMs / steps;
    for (let step = 1; step < steps; step++) {
      timers.push(
        setTimeout(() => {
          set({ ...state, active: { id: job.id, step } });
        }, stepMs * step)
      );
    }
    const started = generation;
    const elapsed = new Promise<void>((resolve) => {
      timers.push(setTimeout(resolve, job.durationMs));
    });
    const done = () => {
      if (started === generation) finish(job);
    };
    void Promise.all([elapsed, job.work?.()]).then(done, done);
  }

  return {
    enqueue(next) {
      // A field queued again replaces its older job (the text may have changed meanwhile).
      const ids = new Set(next.map((j) => j.id));
      jobs = [...jobs.filter((j) => !ids.has(j.id)), ...next];
      set({ ...state, pending: pendingIds() });
      pump();
    },
    stop() {
      generation += 1;
      for (const t of timers) clearTimeout(t);
      timers = [];
      jobs = [];
      set({ ...state, active: null, pending: [] });
    },
  };
}

export function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

export function useFieldReview(): QueueState & { enqueue: (jobs: ReviewJob[]) => void } {
  const [state, setState] = useState<QueueState>(INITIAL_QUEUE);
  const [queue] = useState(() => createReviewQueue(setState));
  useEffect(
    () => () => {
      queue.stop();
    },
    [queue]
  );
  const enqueue = useCallback(
    (jobs: ReviewJob[]) => {
      queue.enqueue(jobs);
    },
    [queue]
  );
  return { ...state, enqueue };
}
