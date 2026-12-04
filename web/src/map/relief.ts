import type { AddLayerObject, RasterDEMSourceSpecification } from "maplibre-gl";

import { MAPTERHORN_TILEJSON_URL } from "./mapStyle";

/**
 * Shaded and tinted relief for the Chile map (ICK-20).
 *
 * `setTerrain` extrudes the surface but does not light it, so mountains render as one flat
 * colour. Shading is a separate `hillshade` layer and colouring by height a separate
 * `color-relief` layer; both read a `raster-dem` source and neither needs terrain to be on.
 *
 * Three things here come from MapLibre's own guidance and are easy to get wrong:
 * the DEM source is **separate** from the terrain one (sharing it makes MapLibre warn and
 * lowers render quality), multi-directional shading is one paint property rather than several
 * stacked layers (that was the pre-5.5 workaround and costs N extra draw passes), and the
 * shadow/highlight colours carry alpha, because pure black and white is what makes relief
 * look harsh.
 *
 * Pure: no MapLibre calls and no IO, so every decision is unit-testable in jsdom.
 */

export const HILLSHADE_SOURCE_ID = "mapterhorn-hillshade";
export const HILLSHADE_LAYER_ID = "chile-hillshade";
export const COLOR_RELIEF_LAYER_ID = "chile-color-relief";

/** Ojos del Salado, the highest point in Chile. */
export const CHILE_MAX_ELEVATION_M = 6893;

export const MIN_INTENSITY = 0;
export const MAX_INTENSITY = 1;
export const DEFAULT_INTENSITY = 0.45;

/**
 * Hypsometric ramp for the Chilean range: coastal green, the central valley in khaki, the
 * precordillera in browns, bare rock grey, then snow. One ramp for the whole country is a
 * simplification — the snow line runs near 5,500 m in the Atacama but far lower in Patagonia.
 *
 * Sea level is fully transparent on purpose. A `color-relief` layer paints every pixel of the
 * DEM, ocean included, and where relief lands in the basemap's layer stack depends on the
 * style: in OpenFreeMap `liberty` the first foreground layer comes after `water`, so an opaque
 * 0 m stop would tint the Pacific green. Fading the ramp in above the shoreline leaves the sea
 * to the basemap whatever the insertion point, instead of relying on layer order to hide it.
 */
const ELEVATION_RAMP: readonly (readonly [number, string])[] = [
  [0, "rgba(47, 107, 65, 0)"],
  [120, "#2f6b41"],
  [500, "#6f9a57"],
  [1000, "#a9b96b"],
  [2000, "#cdbc82"],
  [3000, "#b38a5d"],
  [4000, "#8d6e53"],
  [5000, "#9b9b9b"],
  [6000, "#e4e4e4"],
  [CHILE_MAX_ELEVATION_M, "#ffffff"],
];

/** The elevations the tint ramp stops at, in metres, ascending. */
export function elevationStops(): number[] {
  return ELEVATION_RAMP.map(([metres]) => metres);
}

/**
 * Where relief belongs in a basemap's layer stack: under the first layer that draws
 * buildings, roads or labels, so those stay sharp on top of the shading. `undefined` means
 * the style has nothing to sit under and the caller should append.
 */
const INSERT_BEFORE_PREFIXES = [
  "building",
  "aeroway",
  "road",
  "highway",
  "bridge",
  "label",
  "place",
];

export function resolveInsertBefore(layerIds: readonly string[]): string | undefined {
  return layerIds.find((id) => INSERT_BEFORE_PREFIXES.some((prefix) => id.startsWith(prefix)));
}

export interface ReliefSpec {
  hillshadeSourceId: string;
  hillshadeSource: RasterDEMSourceSpecification;
  hillshadeLayer: Extract<AddLayerObject, { type: "hillshade" }>;
  colorReliefLayer: Extract<AddLayerObject, { type: "color-relief" }>;
}

export interface BuildReliefSpecOptions {
  /** Strength of the shading, 0 to 1; the UI slider drives this. */
  intensity?: number;
  /** How much of the basemap the hypsometric tint covers, 0 to 1. */
  tintOpacity?: number;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

/** Builds the relief layers. Pure: same input, same output. */
export function buildReliefSpec(options: BuildReliefSpecOptions = {}): ReliefSpec {
  const { intensity = DEFAULT_INTENSITY, tintOpacity = 0.35 } = options;

  return {
    hillshadeSourceId: HILLSHADE_SOURCE_ID,
    hillshadeSource: { type: "raster-dem", url: MAPTERHORN_TILEJSON_URL },
    hillshadeLayer: {
      id: HILLSHADE_LAYER_ID,
      type: "hillshade",
      source: HILLSHADE_SOURCE_ID,
      paint: {
        "hillshade-method": "multidirectional",
        "hillshade-exaggeration": clamp(intensity, MIN_INTENSITY, MAX_INTENSITY),
        // Light fixed to the terrain, not the screen: the default `viewport` anchor relights
        // the surface as the map rotates, which reads badly once terrain is on.
        "hillshade-illumination-anchor": "map",
        "hillshade-shadow-color": "rgba(28, 42, 64, 0.45)",
        "hillshade-highlight-color": "rgba(255, 246, 222, 0.35)",
        "hillshade-accent-color": "rgba(42, 56, 76, 0.25)",
      },
    },
    colorReliefLayer: {
      id: COLOR_RELIEF_LAYER_ID,
      type: "color-relief",
      source: HILLSHADE_SOURCE_ID,
      paint: {
        "color-relief-color": [
          "interpolate",
          ["linear"],
          ["elevation"],
          ...ELEVATION_RAMP.flatMap(([metres, colour]) => [metres, colour]),
        ],
        "color-relief-opacity": clamp(tintOpacity, 0, 1),
      },
    },
  };
}
