// One playback cursor drives the whole blind-test replay (HIF-246). `playbackAt` is the pure
// timeline; `usePlayback` moves the cursor with the clock, a speed, the → key and two controls.
import { useCallback, useEffect, useMemo, useState } from "react";

import type { PrecedentsFixture, ThemeId } from "./types";

export type Phase = "intro" | "funnel" | "reading" | "reveal" | "verdict";

export interface PlaybackState {
  phase: Phase;
  elapsedMs: number;
  /** Funnel steps visible. */
  funnelShown: number;
  /** Chapter under the foco during "reading". */
  focusTheme: ThemeId | null;
  /** Chapters already read, the one under the foco included (their findings visible). */
  readThemes: ReadonlySet<ThemeId>;
  /** Reveal pairs visible. */
  revealShown: number;
  /** phase === "verdict" */
  done: boolean;
}

export interface Playback extends PlaybackState {
  /** Jump to the verdict (the → key does the same). */
  skip: () => void;
  restart: () => void;
}

/** Phase boundaries on the timeline, in ms at speed 1. */
export const FUNNEL_AT = 10_000;
export const READING_AT = 16_000;
export const REVEAL_AT = 36_000;
export const VERDICT_AT = 58_000;

/** How often the cursor moves; the steps are seconds apart, so 100 ms reads as continuous. */
const TICK_MS = 100;
/** `?presenta=1`: a little slower, for presenting on stage. */
const PRESENT_SPEED = 0.77;

/** How many of `count` evenly spaced items have appeared `t` ms into a window of `span` ms. */
function shownIn(count: number, t: number, span: number): number {
  if (count === 0 || t < 0) return 0;
  return Math.min(count, Math.floor(t / (span / count)) + 1);
}

function phaseAt(elapsedMs: number): Phase {
  if (elapsedMs < FUNNEL_AT) return "intro";
  if (elapsedMs < READING_AT) return "funnel";
  if (elapsedMs < REVEAL_AT) return "reading";
  if (elapsedMs < VERDICT_AT) return "reveal";
  return "verdict";
}

/** The chapters in reading order (by their ICSARA number). */
export function readingOrder(fixture: PrecedentsFixture): ThemeId[] {
  return [...fixture.chapters].sort((a, b) => a.number - b.number).map((c) => c.id);
}

/** Where everything stands `elapsedMs` into the replay. Pure, so the timeline is testable. */
export function playbackAt(fixture: PrecedentsFixture, elapsedMs: number): PlaybackState {
  const t = Math.max(0, elapsedMs);
  const phase = phaseAt(t);
  const order = readingOrder(fixture);
  const funnelShown =
    phase === "intro" ? 0 : shownIn(fixture.funnel.length, t - FUNNEL_AT, READING_AT - FUNNEL_AT);

  let focusTheme: ThemeId | null = null;
  let readCount = 0;
  if (phase === "reading") {
    readCount = shownIn(order.length, t - READING_AT, REVEAL_AT - READING_AT);
    focusTheme = order[readCount - 1] ?? null;
  } else if (phase === "reveal" || phase === "verdict") {
    readCount = order.length;
  }

  const revealShown =
    phase === "reveal" || phase === "verdict"
      ? shownIn(fixture.reveal.length, t - REVEAL_AT, VERDICT_AT - REVEAL_AT)
      : 0;

  return {
    phase,
    elapsedMs: t,
    funnelShown,
    focusTheme,
    readThemes: new Set(order.slice(0, readCount)),
    revealShown,
    done: phase === "verdict",
  };
}

function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function presentingSpeed(): number {
  return new URLSearchParams(window.location.search).get("presenta") === "1" ? PRESENT_SPEED : 1;
}

/** A run of the clock: it starts at `from` ms on the timeline. A new object restarts it. */
interface Run {
  from: number;
}

export function usePlayback(fixture: PrecedentsFixture, opts?: { speed?: number }): Playback {
  const speed = opts?.speed ?? presentingSpeed();
  const [run, setRun] = useState<Run>(() => ({ from: prefersReducedMotion() ? VERDICT_AT : 0 }));
  const [elapsedMs, setElapsedMs] = useState(run.from);

  useEffect(() => {
    if (run.from >= VERDICT_AT || speed <= 0) return;
    const startedAt = performance.now();
    const id = window.setInterval(() => {
      const next = Math.min(VERDICT_AT, run.from + (performance.now() - startedAt) * speed);
      setElapsedMs(next);
      if (next >= VERDICT_AT) window.clearInterval(id);
    }, TICK_MS);
    return () => {
      window.clearInterval(id);
    };
  }, [run, speed]);

  const skip = useCallback(() => {
    setRun({ from: VERDICT_AT });
    setElapsedMs(VERDICT_AT);
  }, []);

  const restart = useCallback(() => {
    setRun({ from: 0 });
    setElapsedMs(0);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "ArrowRight" || event.altKey || event.ctrlKey || event.metaKey) return;
      const target = event.target;
      if (
        target instanceof HTMLElement &&
        (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
      ) {
        return;
      }
      skip();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  }, [skip]);

  const state = useMemo(() => playbackAt(fixture, elapsedMs), [fixture, elapsedMs]);
  return { ...state, skip, restart };
}
