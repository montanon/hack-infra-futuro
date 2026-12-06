/**
 * The blind test's map inset (HIF-246): every precedent a muted dot, the one whose ICSARA fed the
 * matching highlighted, and the subject (ST5) with a breathing halo.
 *
 * Drawn by deck.gl scatterplots, like the similares overlay (`@/map/similaresLayers`): pixel units,
 * flat on the overlay's plane. Pure: the factory and the frame take no map, so they are unit-tested;
 * PrecedentMapInset is the only map-touching edge.
 */
import { ScatterplotLayer } from "@deck.gl/layers";

import type { PrecedentsFixture } from "./types";

export const PRECEDENT_DOTS_LAYER_ID = "precedentes-dots";
export const SUBJECT_HALO_LAYER_ID = "precedentes-subject-halo";
export const SUBJECT_DOT_LAYER_ID = "precedentes-subject-dot";

type Rgba = [number, number, number, number];

// deck.gl takes RGBA arrays, not CSS: the closest light values of the style guide's tokens.
/** --color-text-muted, faded: a precedent that did not feed the matching. */
const MUTED: Rgba = [103, 91, 180, 110];
/** --color-brand: the precedent that did. */
const USED: Rgba = [30, 21, 93, 255];
/** --color-accent: the one mark of this area, the subject. */
const SUBJECT: Rgba = [255, 62, 82, 255];
const OUTLINE: Rgba = [255, 255, 255, 255];

export const DOT_RADIUS_PIXELS = 5;
export const USED_RADIUS_PIXELS = 7;
export const SUBJECT_RADIUS_PIXELS = 7;
/** How far the halo breathes past the subject's dot at its widest. */
export const HALO_REACH_PIXELS = 12;

/** One point on the inset. */
export interface PrecedentDot {
  expediente: string;
  used: boolean;
  position: [number, number];
}

/** Southwest then northeast corner, the `fitBounds` shape. */
export type InsetBounds = [[number, number], [number, number]];

function finite(lon: number, lat: number): boolean {
  return Number.isFinite(lon) && Number.isFinite(lat);
}

/** The located precedents, the used ones last so they draw on top. */
export function precedentDots(fixture: PrecedentsFixture): PrecedentDot[] {
  return fixture.precedents
    .filter((p) => finite(p.lon, p.lat))
    .map((p) => ({
      expediente: p.expediente,
      used: p.used,
      position: [p.lon, p.lat] as [number, number],
    }))
    .sort((a, b) => Number(a.used) - Number(b.used));
}

/**
 * The inset's layers. `pulse` in [0, 1] is the halo's breath (0: tight and solid, 1: widest and
 * gone); `showPrecedents` false draws only the subject (before the funnel opens).
 */
export function createPrecedentLayers(
  fixture: PrecedentsFixture,
  pulse: number,
  showPrecedents: boolean
): [
  ScatterplotLayer<PrecedentDot>,
  ScatterplotLayer<PrecedentDot>,
  ScatterplotLayer<PrecedentDot>,
] {
  const breath = Math.min(1, Math.max(0, pulse));
  const { subject } = fixture;
  const subjectDot: PrecedentDot[] = finite(subject.lon, subject.lat)
    ? [{ expediente: subject.expediente, used: true, position: [subject.lon, subject.lat] }]
    : [];
  const halo: Rgba = [SUBJECT[0], SUBJECT[1], SUBJECT[2], Math.round(160 * (1 - breath))];
  return [
    new ScatterplotLayer<PrecedentDot>({
      id: PRECEDENT_DOTS_LAYER_ID,
      data: showPrecedents ? precedentDots(fixture) : [],
      pickable: false,
      radiusUnits: "pixels",
      lineWidthUnits: "pixels",
      stroked: true,
      getPosition: (d) => d.position,
      getRadius: (d) => (d.used ? USED_RADIUS_PIXELS : DOT_RADIUS_PIXELS),
      getFillColor: (d) => (d.used ? USED : MUTED),
      getLineColor: OUTLINE,
      getLineWidth: (d) => (d.used ? 2 : 1),
    }),
    new ScatterplotLayer<PrecedentDot>({
      id: SUBJECT_HALO_LAYER_ID,
      data: subjectDot,
      pickable: false,
      radiusUnits: "pixels",
      lineWidthUnits: "pixels",
      filled: false,
      stroked: true,
      getPosition: (d) => d.position,
      getRadius: SUBJECT_RADIUS_PIXELS + HALO_REACH_PIXELS * breath,
      getLineColor: halo,
      getLineWidth: 2,
      updateTriggers: { getRadius: breath, getLineColor: breath },
    }),
    new ScatterplotLayer<PrecedentDot>({
      id: SUBJECT_DOT_LAYER_ID,
      data: subjectDot,
      pickable: false,
      radiusUnits: "pixels",
      lineWidthUnits: "pixels",
      stroked: true,
      getPosition: (d) => d.position,
      getRadius: SUBJECT_RADIUS_PIXELS,
      getFillColor: SUBJECT,
      getLineColor: OUTLINE,
      getLineWidth: 2,
    }),
  ];
}

/** The frame around the subject and every located precedent; null when the subject has no point. */
export function insetBounds(fixture: PrecedentsFixture): InsetBounds | null {
  const { subject } = fixture;
  if (!finite(subject.lon, subject.lat)) return null;
  const points = [subject.lon, ...precedentDots(fixture).map((d) => d.position[0])];
  const lats = [subject.lat, ...precedentDots(fixture).map((d) => d.position[1])];
  return [
    [Math.min(...points), Math.min(...lats)],
    [Math.max(...points), Math.max(...lats)],
  ];
}
