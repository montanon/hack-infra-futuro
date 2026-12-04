import type { AddLayerObject, SourceSpecification } from "maplibre-gl";

/**
 * The environmental zones, as native MapLibre layers.
 *
 * Native on purpose: deck.gl's own documentation says "deck.gl layers are not draped over
 * MapLibre terrain", and the RFC that would change it (deck.gl#10758) is open. A protected
 * area or a basin drawn with deck.gl would float over the Andes or cut through them —
 * exactly where these polygons are. MapLibre's `fill` and `line` are part of the terrain
 * pipeline and drape natively, so the zones use those. The project points stay on deck.gl:
 * they are point data and tolerate the offset.
 *
 * Pure: no MapLibre calls and no IO, so the colours, the ordering and the picking payload
 * are all testable in jsdom.
 */

export type EnvLayerKey = "basins" | "saturated-zones";

export interface EnvLayerStyle {
  key: EnvLayerKey;
  /** What the toggle says. */
  label: string;
  /** Fill and outline, as CSS colours. */
  fill: string;
  line: string;
  fillOpacity: number;
  /** Who publishes it; the card says so without depending on the attributes that survived. */
  source: string;
}

/**
 * Basins are context: a wide, quiet wash you read the country through. Saturated zones are
 * the finding — where the state itself has declared the air is already past the limit — so
 * they are the warm, heavier colour.
 */
export const ENV_LAYER_STYLES: readonly EnvLayerStyle[] = [
  {
    key: "basins",
    label: "Cuencas",
    fill: "#2d7dd2",
    line: "#5fa8e8",
    fillOpacity: 0.12,
    source: "Dirección General de Aguas (DGA), vía IDE de la SMA",
  },
  {
    key: "saturated-zones",
    label: "Zonas saturadas",
    fill: "#e05c3e",
    line: "#ff9f7a",
    fillOpacity: 0.35,
    source: "Ministerio del Medio Ambiente, vía IDE de la SMA",
  },
];

export const ENV_SOURCE_PREFIX = "env-";

export function envSourceId(key: EnvLayerKey): string {
  return `${ENV_SOURCE_PREFIX}${key}`;
}

export function envFillLayerId(key: EnvLayerKey): string {
  return `${ENV_SOURCE_PREFIX}${key}-fill`;
}

export function envLineLayerId(key: EnvLayerKey): string {
  return `${ENV_SOURCE_PREFIX}${key}-line`;
}

/** Where the capture writes each layer (ICK-17). */
export function envDataUrl(key: EnvLayerKey): string {
  return `/data/env/${key}.geojson`;
}

export function envSource(key: EnvLayerKey): SourceSpecification {
  // `generateId` gives every feature an id, which is what feature-state hover would need
  // later; the data itself carries no stable id.
  return { type: "geojson", data: envDataUrl(key), generateId: true };
}

export interface EnvLayerSpec {
  style: EnvLayerStyle;
  sourceId: string;
  source: SourceSpecification;
  fill: Extract<AddLayerObject, { type: "fill" }>;
  line: Extract<AddLayerObject, { type: "line" }>;
}

export function buildEnvLayers(): EnvLayerSpec[] {
  return ENV_LAYER_STYLES.map((style) => ({
    style,
    sourceId: envSourceId(style.key),
    source: envSource(style.key),
    fill: {
      id: envFillLayerId(style.key),
      type: "fill",
      source: envSourceId(style.key),
      paint: { "fill-color": style.fill, "fill-opacity": style.fillOpacity },
    },
    line: {
      id: envLineLayerId(style.key),
      type: "line",
      source: envSourceId(style.key),
      paint: { "line-color": style.line, "line-width": 1, "line-opacity": 0.8 },
    },
  }));
}

/** Every layer id this module owns, fill and outline, in draw order. */
export function envLayerIds(): string[] {
  return ENV_LAYER_STYLES.flatMap((style) => [
    envFillLayerId(style.key),
    envLineLayerId(style.key),
  ]);
}

/**
 * Where the zones belong in the stack: **above** the relief, so they are not buried under
 * the hillshade, and **below** the basemap's labels, so place names stay readable on top of
 * them. The relief layers are inserted before the basemap's first foreground layer
 * (`relief.ts`), so inserting the zones before that same layer puts them straight after.
 */
export function resolveEnvInsertBefore(
  layerIds: readonly string[],
  reliefInsertBefore: string | undefined
): string | undefined {
  return reliefInsertBefore !== undefined && layerIds.includes(reliefInsertBefore)
    ? reliefInsertBefore
    : undefined;
}

export interface EnvZonePick {
  layer: EnvLayerKey;
  label: string;
  name: string;
  /** Where the data comes from, always present — `details` depends on the capture. */
  source: string;
  /** Everything else the capture kept, in the order it was written. */
  details: [string, string][];
}

const PICKABLE = new Set<string>(ENV_LAYER_STYLES.map((style) => envFillLayerId(style.key)));

/**
 * The zone under the cursor, from `map.queryRenderedFeatures`. Only the fill layers are
 * pickable: an outline is a one-pixel target and the fill under it says the same thing.
 */
export function pickEnvZone(
  features: readonly { layer?: { id?: string }; properties?: Record<string, unknown> }[]
): EnvZonePick | null {
  const hit = features.find((feature) => PICKABLE.has(feature.layer?.id ?? ""));
  if (!hit) return null;
  const style = ENV_LAYER_STYLES.find(
    (candidate) => envFillLayerId(candidate.key) === hit.layer?.id
  );
  if (!style) return null;
  const properties = hit.properties ?? {};
  const name = typeof properties.name === "string" ? properties.name : "";
  return {
    layer: style.key,
    label: style.label,
    name,
    source: style.source,
    details: Object.entries(properties)
      .filter(([key, value]) => key !== "name" && value !== null && value !== "")
      .map(([key, value]) => [key, String(value)]),
  };
}
