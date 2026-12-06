import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import fixtureJson from "./fixture.json";
import type { PrecedentsFixture } from "./types";
import {
  FUNNEL_AT,
  READING_AT,
  REVEAL_AT,
  VERDICT_AT,
  playbackAt,
  readingOrder,
  usePlayback,
} from "./usePlayback";

const fixture = fixtureJson as PrecedentsFixture;
const order = readingOrder(fixture);

describe("playbackAt", () => {
  it("opens on the intro with nothing shown", () => {
    const p = playbackAt(fixture, 0);
    expect(p.phase).toBe("intro");
    expect(p.funnelShown).toBe(0);
    expect(p.focusTheme).toBeNull();
    expect(p.readThemes.size).toBe(0);
    expect(p.revealShown).toBe(0);
    expect(p.done).toBe(false);
    expect(playbackAt(fixture, FUNNEL_AT - 1).phase).toBe("intro");
  });

  it("shows the funnel steps one by one, evenly spaced", () => {
    const n = fixture.funnel.length;
    const step = (READING_AT - FUNNEL_AT) / n;
    expect(playbackAt(fixture, FUNNEL_AT).phase).toBe("funnel");
    expect(playbackAt(fixture, FUNNEL_AT).funnelShown).toBe(1);
    expect(playbackAt(fixture, FUNNEL_AT + step - 1).funnelShown).toBe(1);
    expect(playbackAt(fixture, FUNNEL_AT + step).funnelShown).toBe(2);
    expect(playbackAt(fixture, READING_AT - 1).funnelShown).toBe(n);
    expect(playbackAt(fixture, VERDICT_AT).funnelShown).toBe(n);
  });

  it("steps the foco through the chapters in order while reading", () => {
    const step = (REVEAL_AT - READING_AT) / order.length;
    const first = playbackAt(fixture, READING_AT);
    expect(first.phase).toBe("reading");
    expect(first.focusTheme).toBe(order[0]);
    expect([...first.readThemes]).toEqual([order[0]]);

    const second = playbackAt(fixture, READING_AT + step);
    expect(second.focusTheme).toBe(order[1]);
    expect([...second.readThemes]).toEqual(order.slice(0, 2));

    const last = playbackAt(fixture, REVEAL_AT - 1);
    expect(last.focusTheme).toBe(order[order.length - 1]);
    expect(last.readThemes.size).toBe(order.length);
  });

  it("reveals the pairs after reading, with every chapter read and no foco", () => {
    const p = playbackAt(fixture, REVEAL_AT);
    expect(p.phase).toBe("reveal");
    expect(p.focusTheme).toBeNull();
    expect(p.readThemes.size).toBe(order.length);
    expect(p.revealShown).toBe(Math.min(1, fixture.reveal.length));
    expect(playbackAt(fixture, VERDICT_AT - 1).revealShown).toBe(fixture.reveal.length);
  });

  it("ends on the verdict and stays there", () => {
    for (const t of [VERDICT_AT, VERDICT_AT * 3]) {
      const p = playbackAt(fixture, t);
      expect(p.phase).toBe("verdict");
      expect(p.done).toBe(true);
      expect(p.revealShown).toBe(fixture.reveal.length);
    }
  });

  it("treats a negative time as the start", () => {
    expect(playbackAt(fixture, -500).phase).toBe("intro");
  });
});

describe("usePlayback", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("advances with the clock at the given speed, skips on → and restarts", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => usePlayback(fixture, { speed: 2 }));
    expect(result.current.phase).toBe("intro");

    act(() => {
      vi.advanceTimersByTime(FUNNEL_AT / 2 + 100);
    });
    expect(result.current.phase).toBe("funnel");

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight" }));
    });
    expect(result.current.done).toBe(true);

    act(() => {
      result.current.restart();
    });
    expect(result.current.phase).toBe("intro");
    expect(result.current.elapsedMs).toBe(0);
  });

  it("starts at the verdict when the person prefers reduced motion", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    const { result } = renderHook(() => usePlayback(fixture));
    expect(result.current.done).toBe(true);
  });
});
