import { render, screen } from "@testing-library/react";
import { useEffect } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FakeMap, FakeMapLibreOverlay } from "@/test/fakeMaplibre";

import fixtureJson from "./fixture.json";
import { OTHER_COMUNA, SEARCHING, comparablesCaption } from "./ingresoDraft";
import { IngresoMap } from "./IngresoMap";
import type { PrecedentsFixture } from "./types";

const fixture = fixtureJson as PrecedentsFixture;

// jsdom has no WebGL: the map hands over a stand-in at once, the overlay keeps its layers.
vi.mock("@deck.gl/maplibre", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return { MapLibreOverlay: fake.FakeMapLibreOverlay };
});
vi.mock("@/components/ChileMap", () => ({
  ChileMap: ({ onMapReady }: { onMapReady: (m: object) => void }) => {
    useEffect(() => {
      onMapReady(new FakeMap({}));
    }, [onMapReady]);
    return <div data-testid="chile-map" />;
  },
}));

describe("IngresoMap", () => {
  beforeEach(() => {
    FakeMapLibreOverlay.instances.length = 0;
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows the site for the draft's comuna, then the comparables once the review starts", async () => {
    const props = { fixture, comuna: fixture.subject.comuna };
    const { rerender } = render(<IngresoMap {...props} searched={false} />);
    expect(screen.getByRole("figure")).toBeInTheDocument();
    expect(screen.queryByRole("status")).toBeNull();

    rerender(<IngresoMap {...props} searched />);
    expect(await screen.findByText(comparablesCaption(fixture))).toBeInTheDocument();
    expect(screen.queryByText(SEARCHING)).toBeNull();
  });

  it("builds the caption from the fixture's used precedents", () => {
    const used = fixture.precedents.filter((p) => p.used);
    const caption = comparablesCaption(fixture);
    expect(caption).toContain(`${String(used.length)} con primer ICSARA`);
    for (const p of used) expect(caption).toContain(`${p.name}, ${p.comuna}`);
  });

  it("hides the map with no comuna, and shows a note rather than a wrong site for another", () => {
    const { container, rerender } = render(
      <IngresoMap fixture={fixture} comuna="  " searched={false} />
    );
    expect(container).toBeEmptyDOMElement();

    rerender(<IngresoMap fixture={fixture} comuna="Antofagasta" searched />);
    expect(screen.getByText(OTHER_COMUNA)).toBeInTheDocument();
    expect(screen.queryByRole("figure")).toBeNull();
  });

  it("keeps the caption when the basemap is left out", async () => {
    render(
      <IngresoMap
        fixture={fixture}
        comuna={fixture.subject.comuna.toUpperCase()}
        searched
        map={false}
      />
    );
    expect(screen.queryByRole("figure")).toBeNull();
    expect(await screen.findByText(comparablesCaption(fixture))).toBeInTheDocument();
  });
});
