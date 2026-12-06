import { describe, expect, it } from "vitest";

import fixtureJson from "./fixture.json";
import {
  createPrecedentLayers,
  HALO_REACH_PIXELS,
  insetBounds,
  PRECEDENT_DOTS_LAYER_ID,
  precedentDots,
  SUBJECT_DOT_LAYER_ID,
  SUBJECT_HALO_LAYER_ID,
  SUBJECT_RADIUS_PIXELS,
} from "./precedentLayers";
import type { Precedent, PrecedentsFixture } from "./types";

const base = fixtureJson as PrecedentsFixture;

function precedent(overrides: Partial<Precedent>): Precedent {
  return {
    expediente: "1",
    name: "Otro centro de datos",
    comuna: "Quilicura",
    filed_on: "2021-01-01",
    outcome: "En calificación",
    lon: -70.73,
    lat: -33.36,
    icsara: "solo segunda ronda",
    used: false,
    n_obs: 0,
    ...overrides,
  };
}

const fixture: PrecedentsFixture = {
  ...base,
  precedents: [
    precedent({ expediente: "used", used: true, lon: -70.7, lat: -33.25 }),
    precedent({ expediente: "muted" }),
    precedent({ expediente: "nowhere", lon: Number.NaN }),
  ],
};

describe("the precedents inset's layers", () => {
  it("draws every located precedent, the used one last, and the subject on top", () => {
    const [dots, halo, subject] = createPrecedentLayers(fixture, 0, true);
    expect([dots.id, halo.id, subject.id]).toEqual([
      PRECEDENT_DOTS_LAYER_ID,
      SUBJECT_HALO_LAYER_ID,
      SUBJECT_DOT_LAYER_ID,
    ]);
    expect(precedentDots(fixture).map((d) => d.expediente)).toEqual(["muted", "used"]);
    expect(subject.props.data).toEqual([
      expect.objectContaining({ position: [fixture.subject.lon, fixture.subject.lat] }),
    ]);
  });

  it("draws only the subject before the funnel opens", () => {
    const [dots, , subject] = createPrecedentLayers(fixture, 0, false);
    expect(dots.props.data).toEqual([]);
    expect(subject.props.data).toHaveLength(1);
  });

  it("breathes the subject's halo out and fades it as it widens", () => {
    const [, tight] = createPrecedentLayers(fixture, 0, true);
    const [, wide] = createPrecedentLayers(fixture, 1, true);
    expect(tight.props.getRadius).toBe(SUBJECT_RADIUS_PIXELS);
    expect(wide.props.getRadius).toBe(SUBJECT_RADIUS_PIXELS + HALO_REACH_PIXELS);
    expect(wide.props.getLineColor).toHaveProperty("3", 0);
  });

  it("frames the subject and the located precedents, and nothing without a subject point", () => {
    expect(insetBounds(fixture)).toEqual([
      [Math.min(fixture.subject.lon, -70.73), Math.min(fixture.subject.lat, -33.36)],
      [Math.max(fixture.subject.lon, -70.7), Math.max(fixture.subject.lat, -33.25)],
    ]);
    const lost = { ...fixture, subject: { ...fixture.subject, lat: Number.NaN } };
    expect(insetBounds(lost)).toBeNull();
  });
});
