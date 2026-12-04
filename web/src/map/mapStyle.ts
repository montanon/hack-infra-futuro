import type {
  ExpressionSpecification,
  LngLatBoundsLike,
  ProjectionSpecification,
  RasterDEMSourceSpecification,
  SkySpecification,
  TerrainSpecification,
} from "maplibre-gl";

/**
 * Every piece of the flyable 3D Chile view as plain data: the keyless OpenFreeMap
 * basemap URL, the Mapterhorn raster-dem source, terrain exaggeration, the sky
 * property and the projection. No MapLibre calls and no IO, so the whole "style"
 * is unit-testable in jsdom (ICK-13). The component applies the pieces on `load`
 * (`addSource` → `setTerrain` → `setSky` → `setProjection`) because the basemap
 * itself is a remote style URL that cannot be merged offline.
 *
 * v6 note: `sky` is a style root property applied with `map.setSky`, not a layer.
 */

export const OPENFREEMAP_STYLES_URL = "https://tiles.openfreemap.org/styles";
export const MAPTERHORN_TILEJSON_URL = "https://tiles.mapterhorn.com/tilejson.json";
export const TERRAIN_SOURCE_ID = "mapterhorn-dem";

/** Chile mainland plus the far south: roughly lon -76…-66, lat -56…-17. */
export const CHILE_BOUNDS: LngLatBoundsLike = [
  [-76, -56],
  [-66, -17],
];

/** Moderate tilt: the whole-country globe reads best near 45°; users can still pitch to 85°. */
export const INITIAL_PITCH = 45;
export const MAX_PITCH = 85;

/** OpenFreeMap's two keyless basemap styles. */
export type BasemapName = "liberty" | "dark";
export type ProjectionName = "globe" | "mercator";

/** One stop of the scripted "Fly Chile" tour, flown north to south. */
export interface FlyWaypoint {
  name: string;
  /** [longitude, latitude]. */
  center: [number, number];
  zoom: number;
  pitch: number;
}

export const CHILE_FLY_WAYPOINTS: readonly FlyWaypoint[] = [
  { name: "Arica", center: [-70.31, -18.48], zoom: 10, pitch: 55 },
  { name: "Santiago", center: [-70.67, -33.45], zoom: 10, pitch: 55 },
  { name: "Punta Arenas", center: [-70.9, -53.16], zoom: 9, pitch: 55 },
];

/**
 * What the map needs beyond the remote basemap URL: terrain, sky, projection and
 * the scripted flight, all as serialisable data.
 */
export interface ChileMapSpec {
  /** Keyless basemap style URL handed to the Map `style` option. */
  basemapUrl: string;
  /** Camera fitted on first render. */
  bounds: LngLatBoundsLike;
  pitch: number;
  maxPitch: number;
  projection: ProjectionSpecification;
  terrainSourceId: string;
  terrainSource: RasterDEMSourceSpecification;
  /** Passed verbatim to `map.setTerrain`: source id + exaggeration. */
  terrain: TerrainSpecification;
  /** Passed verbatim to `map.setSky`. */
  sky: SkySpecification;
  flyWaypoints: readonly FlyWaypoint[];
}

export interface BuildChileMapStyleOptions {
  basemap?: BasemapName;
  /** Vertical exaggeration for `setTerrain`; 1 renders true scale. */
  exaggeration?: number;
  projection?: ProjectionName;
}

const DEFAULT_EXAGGERATION = 1.4;

// Show the atmosphere ring on the zoomed-out globe, fade it while flying in close.
const ATMOSPHERE_FADE: ExpressionSpecification = ["interpolate", ["linear"], ["zoom"], 5, 1, 8, 0];

/** Builds the flyable 3D Chile style pieces. Pure: same input, same output. */
export function buildChileMapStyle(options: BuildChileMapStyleOptions = {}): ChileMapSpec {
  const {
    basemap = "liberty",
    exaggeration = DEFAULT_EXAGGERATION,
    projection = "globe",
  } = options;

  return {
    basemapUrl: `${OPENFREEMAP_STYLES_URL}/${basemap}`,
    bounds: CHILE_BOUNDS,
    pitch: INITIAL_PITCH,
    maxPitch: MAX_PITCH,
    projection: { type: projection },
    terrainSourceId: TERRAIN_SOURCE_ID,
    terrainSource: {
      type: "raster-dem",
      url: MAPTERHORN_TILEJSON_URL,
    },
    terrain: { source: TERRAIN_SOURCE_ID, exaggeration },
    sky: {
      "sky-color": "#1f8bf2",
      "horizon-color": "#f0f6ff",
      "fog-color": "#f0f6ff",
      "sky-horizon-blend": 0.6,
      "horizon-fog-blend": 0.5,
      "fog-ground-blend": 0.5,
      "atmosphere-blend": ATMOSPHERE_FADE,
    },
    flyWaypoints: CHILE_FLY_WAYPOINTS,
  };
}
