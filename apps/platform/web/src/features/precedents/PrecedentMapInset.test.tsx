import { act, render, screen } from "@testing-library/react";
import { useEffect } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FakeMap, FakeMapLibreOverlay } from "@/test/fakeMaplibre";

import fixtureJson from "./fixture.json";
import { INSET_TIMEOUT_MS, PrecedentMapInset } from "./PrecedentMapInset";
import type { PrecedentsFixture } from "./types";
import { playbackAt, type Playback } from "./usePlayback";

const fixture = fixtureJson as PrecedentsFixture;
const map = { ready: true };

// jsdom has no WebGL: the map hands over a stand-in at once (or never), the overlay keeps its layers.
vi.mock("@deck.gl/maplibre", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return { MapLibreOverlay: fake.FakeMapLibreOverlay };
});
vi.mock("@/components/ChileMap", () => ({
  ChileMap: ({ onMapReady }: { onMapReady: (m: object) => void }) => {
    useEffect(() => {
      if (map.ready) onMapReady(new FakeMap({}));
    }, [onMapReady]);
    return <div data-testid="chile-map" />;
  },
}));

function playback(elapsedMs: number): Playback {
  return { ...playbackAt(fixture, elapsedMs), elapsedMs, skip: vi.fn(), restart: vi.fn() };
}

describe("PrecedentMapInset", () => {
  beforeEach(() => {
    FakeMapLibreOverlay.instances.length = 0;
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
    map.ready = true;
  });

  it("frames the subject and its precedents once the map is ready", () => {
    render(<PrecedentMapInset fixture={fixture} playback={playback(20_000)} />);
    expect(screen.getByRole("figure")).toHaveAttribute("data-ready", "true");
    expect(screen.getByText(fixture.subject.name)).toBeInTheDocument();
    expect(FakeMapLibreOverlay.instances).toHaveLength(1);
  });

  it("leaves the screen when the map never loads", () => {
    vi.useFakeTimers();
    map.ready = false;
    const { container } = render(<PrecedentMapInset fixture={fixture} playback={playback(0)} />);
    act(() => {
      vi.advanceTimersByTime(INSET_TIMEOUT_MS);
    });
    expect(container).toBeEmptyDOMElement();
  });
});
