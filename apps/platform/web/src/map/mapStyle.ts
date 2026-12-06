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
/**
 * The vector TileJSON OpenFreeMap's styles name as their `openmaptiles` source (checked 2026-12-06).
 * Only preloaded (HIF-247): if a style ever names another, the map still reads the style's own.
 */
export const OPENFREEMAP_PLANET_URL = "https://tiles.openfreemap.org/planet";
/**
 * Mapterhorn's elevation tiles, spelled out rather than read from its TileJSON
 * (`https://tiles.mapterhorn.com/tilejson.json`, checked 2026-12-06): a `url` source fetches that
 * document before its first tile, one round trip of 300-600 ms from Chile on every load, for both
 * DEM sources (HIF-247). Same tiles, same encoding, same relief.
 */
export const MAPTERHORN_TILES_URL = "https://tiles.mapterhorn.com/{z}/{x}/{y}.webp";
export const MAPTERHORN_ATTRIBUTION =
  "<a href='https://mapterhorn.com/attribution'>© Mapterhorn</a>";

/** A Mapterhorn raster-dem source with nothing left to look up before the first tile. */
export function mapterhornDemSource(): RasterDEMSourceSpecification {
  return {
    type: "raster-dem",
    tiles: [MAPTERHORN_TILES_URL],
    encoding: "terrarium",
    tileSize: 512,
    attribution: MAPTERHORN_ATTRIBUTION,
  };
}
export const TERRAIN_SOURCE_ID = "mapterhorn-dem";

/** Chile mainland plus the far south: roughly lon -76…-66, lat -56…-17. */
export const CHILE_BOUNDS: LngLatBoundsLike = [
  [-76, -56],
  [-66, -17],
];

/**
 * A slight tilt: enough that the terrain reads as relief rather than a flat picture, little
 * enough that a 4,300 km country does not foreshorten into a sliver. Drag the compass (or the
 * right mouse button) to go further; the camera still allows up to `MAX_PITCH`.
 */
export const INITIAL_PITCH = 25;
export const MAX_PITCH = 85;

/**
 * Far enough out to hold the whole country, close enough that the rest of the planet is not
 * the view. If the initial `fitBounds` ever resolves below this, the camera is pushed in and
 * the ends of the country fall off the screen — the on-screen readout shows the zoom and
 * flags the floor, so check it after changing this.
 */
export const MIN_ZOOM = 4;

/**
 * Keeps the camera centre inside Chile.
 *
 * `maxBounds` cannot do this here: on a globe MapLibre constrains with
 * `verticalPerspectiveConstrain`, which clamps only latitude-to-pole and zoom and ignores the
 * `lngRange`/`latRange` that `maxBounds` sets (verified in 6.19; upstream issues #5474 and
 * #6483 are open). The supported way out is the `transformConstrain` callback, which the camera
 * consults *before* the projection's own constrain, so it holds on globe and on mercator alike.
 *
 * Numbers in, numbers out: the component wraps this in a `LngLat`, so this module stays free of
 * MapLibre at runtime.
 */
export function constrainCentreToChile(lng: number, lat: number): { lng: number; lat: number } {
  const [[west, south], [east, north]] = CHILE_BOUNDS as [[number, number], [number, number]];
  return {
    lng: Math.min(east, Math.max(west, lng)),
    lat: Math.min(north, Math.max(south, lat)),
  };
}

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
  /** Floor on zoom, so the camera cannot pull back to the whole planet. */
  minZoom: number;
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

/**
 * What the basemap requests first, one after the other: its style, then the TileJSON the style names.
 * Preloading them as the map screen opens takes those round trips off the path to a drawn map (HIF-247).
 */
export function basemapPreloads(options: BuildChileMapStyleOptions = {}): string[] {
  return [buildChileMapStyle(options).basemapUrl, OPENFREEMAP_PLANET_URL];
}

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
    minZoom: MIN_ZOOM,
    projection: { type: projection },
    terrainSourceId: TERRAIN_SOURCE_ID,
    terrainSource: mapterhornDemSource(),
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
