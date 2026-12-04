import { CHILE_BOUNDS, MIN_ZOOM } from "./mapStyle";

/**
 * A readable description of where the camera is and whether the constraint is holding it.
 *
 * `maxBounds` does nothing on a globe, so the camera is held by a `transformConstrain`
 * callback (see `constrainCentreToChile`). That callback is invisible: the map simply stops
 * moving. This turns it into something you can read off the screen and quote — which edge is
 * clamped, how far the zoom is from its floor — so camera limits can be tuned against numbers
 * instead of impressions.
 *
 * Pure: takes a camera state, returns strings and flags. No MapLibre, no IO.
 */

export interface CameraState {
  lng: number;
  lat: number;
  zoom: number;
  pitch: number;
  bearing: number;
}

export interface CameraReadout {
  zoom: string;
  centre: string;
  pitch: string;
  bearing: string;
  /** The limits in force, so the readout explains itself. */
  limits: string;
  /** The camera is as far out as it is allowed to go. */
  atZoomFloor: boolean;
  /** The centre is pinned against the east or west edge of the bounds. */
  clampedLng: boolean;
  /** The centre is pinned against the north or south edge of the bounds. */
  clampedLat: boolean;
}

// A clamped value lands exactly on the edge; floating point makes "exactly" approximate.
const EDGE_EPSILON = 1e-6;
const ZOOM_FLOOR_EPSILON = 0.01;

function atEdge(value: number, low: number, high: number): boolean {
  return Math.abs(value - low) < EDGE_EPSILON || Math.abs(value - high) < EDGE_EPSILON;
}

export function describeCamera(state: CameraState): CameraReadout {
  const [[west, south], [east, north]] = CHILE_BOUNDS as [[number, number], [number, number]];
  return {
    zoom: state.zoom.toFixed(2),
    centre: `${state.lng.toFixed(3)}, ${state.lat.toFixed(3)}`,
    pitch: `${Math.round(state.pitch).toFixed(0)}°`,
    bearing: `${Math.round(state.bearing).toFixed(0)}°`,
    limits: `zoom ≥ ${MIN_ZOOM.toFixed(1)} · lng ${west.toFixed(0)}…${east.toFixed(0)} · lat ${south.toFixed(0)}…${north.toFixed(0)}`,
    atZoomFloor: state.zoom - MIN_ZOOM < ZOOM_FLOOR_EPSILON,
    clampedLng: atEdge(state.lng, west, east),
    clampedLat: atEdge(state.lat, south, north),
  };
}
