import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import "@/map/chile-map.css";
import { buildChileMapStyle, constrainCentreToChile, type FlyWaypoint } from "@/map/mapStyle";
import {
  COLOR_RELIEF_LAYER_ID,
  HILLSHADE_LAYER_ID,
  MAX_INTENSITY,
  buildReliefSpec,
  resolveInsertBefore,
} from "@/map/relief";
import { ensureMaplibreWorker } from "@/map/worker";

// The basins and saturated-zone overlays (env layers) read `web/public/data/env/*`, which
// this dataset does not carry; they are out of scope here and still need porting onto
// `packages/map-data` in a follow-up (see the HIF-54 handoff).

const RELIEF_LAYER_IDS = [COLOR_RELIEF_LAYER_ID, HILLSHADE_LAYER_ID] as const;

export interface ChileMapProps {
  /** Called once the MapLibre instance exists, before its basemap finishes loading. */
  onMapInit?: (map: maplibregl.Map) => void;
  onMapReady?: (map: maplibregl.Map) => void;
}

// Loading, error and ready are three distinct screens: a tile-source failure must
// never render as a blank page. `degraded` marks post-load trouble (e.g. a dead
// DEM tile) that leaves the basemap usable.
type MapStatus =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; degraded?: string };

function describeError(err: unknown): string {
  if (err instanceof Error) return err.message;
  if (typeof err === "object" && err !== null && "message" in err) return String(err.message);
  return String(err);
}

/** Resolves when the next `moveend` fires — one leg of the scripted flight. */
function awaitMoveEnd(map: maplibregl.Map): Promise<void> {
  return new Promise((resolve) => {
    map.once("moveend", () => {
      resolve();
    });
  });
}

/**
 * Zoom past which the elevation tiles are over-zoomed instead of fetched: the relief reads the
 * same at street level but the requests stop growing four-fold per level.
 */
const DEM_MAX_ZOOM = 11;

/** Tiles each source keeps decoded; the default is generous for a 3D view on a phone. */
const TILE_CACHE_SIZE = 150;

/** How long the basemap may take before the loading state turns into an error. */
const LOADING_TIMEOUT_MS = 20_000;

function flyLeg(map: maplibregl.Map, waypoint: FlyWaypoint): Promise<void> {
  // Listen before flying: a jump already at the target can end instantly.
  const done = awaitMoveEnd(map);
  map.flyTo({
    center: waypoint.center,
    zoom: waypoint.zoom,
    pitch: waypoint.pitch,
    speed: 0.6,
    curve: 1.5,
    essential: true,
  });
  return done;
}

/**
 * Fullscreen, keyless 3D map of Chile on a globe: OpenFreeMap basemap plus
 * Mapterhorn terrain at a 65-degree pitch, with a scripted "Fly Chile" tour.
 * Spike for ICK-13.
 */
export function ChileMap({ onMapInit, onMapReady }: ChileMapProps) {
  const spec = useMemo(() => buildChileMapStyle(), []);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  // The callbacks can change identity every render; the map must not be rebuilt for them.
  const onMapInitRef = useRef(onMapInit);
  const onMapReadyRef = useRef(onMapReady);
  const cancelledRef = useRef(false);
  const [status, setStatus] = useState<MapStatus>({ kind: "loading" });
  const [flying, setFlying] = useState(false);

  useEffect(() => {
    onMapInitRef.current = onMapInit;
    onMapReadyRef.current = onMapReady;
  });

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    cancelledRef.current = false;
    let alive = true;

    // Construction throws synchronously when WebGL2 is unavailable (required by
    // maplibre-gl v6). Reporting goes through a microtask so this effect only
    // synchronizes with MapLibre, never sets state in its body.
    const fail = (err: unknown) => {
      const message = describeError(err);
      queueMicrotask(() => {
        if (alive) setStatus({ kind: "error", message });
      });
    };

    // A hung tile-source can leave `load` and `error` unfired forever; never let
    // the map sit on a permanent spinner.
    const loadingTimeout = window.setTimeout(() => {
      setStatus((prev) =>
        prev.kind === "loading"
          ? { kind: "error", message: "El mapa base tardó demasiado en cargar" }
          : prev
      );
    }, LOADING_TIMEOUT_MS);

    let map: maplibregl.Map;
    try {
      ensureMaplibreWorker();
      map = new maplibregl.Map({
        container,
        style: spec.basemapUrl,
        bounds: spec.bounds,
        fitBoundsOptions: { padding: 24 },
        pitch: spec.pitch,
        maxPitch: spec.maxPitch,
        minZoom: spec.minZoom,
        // `maxBounds` is ignored on a globe (see constrainCentreToChile); this callback is
        // consulted before the projection's own constrain, so the camera stays on Chile.
        transformConstrain: (lngLat, zoom) => {
          const { lng, lat } = constrainCentreToChile(lngLat.lng, lngLat.lat);
          return { center: new maplibregl.LngLat(lng, lat), zoom };
        },
        attributionControl: { compact: true },
        // Speed: tiles appear at once instead of cross-fading, retina is capped at 2x (a 3x
        // phone shades 2.25x more pixels for no visible gain), tiles in flight for a zoom level
        // we already left are dropped, and cached tiles are not re-fetched when they expire.
        fadeDuration: 0,
        pixelRatio: Math.min(window.devicePixelRatio, 2),
        maxTileCacheSize: TILE_CACHE_SIZE,
        refreshExpiredTiles: false,
        cancelPendingTileRequestsWhileZooming: true,
      });
    } catch (err: unknown) {
      fail(err);
      return;
    }
    mapRef.current = map;
    onMapInitRef.current?.(map);

    // No zoom/compass control: it overlapped "Volar por Chile" in the top-right corner, and the
    // wheel, pinch and right-drag already zoom, tilt and rotate (HIF-236).

    // Set up on `style.load` (the style is parsed) rather than `load`, which waits for every tile
    // in view, DEM included: the overlay can draw as soon as the basemap style is there. `load`
    // stays as the fallback, and the guard makes the setup run once.
    let prepared = false;
    const prepare = () => {
      if (prepared) return;
      prepared = true;
      try {
        map.addSource(spec.terrainSourceId, { ...spec.terrainSource, maxzoom: DEM_MAX_ZOOM });
        map.setTerrain(spec.terrain);
        map.setSky(spec.sky);
        map.setProjection(spec.projection);

        // Relief rides on its own DEM source: sharing the terrain one makes MapLibre warn
        // and lowers quality. The tint goes in first so the shading draws on top of it, and
        // both go under the basemap's buildings, roads and labels.
        const reliefSpec = buildReliefSpec({ intensity: MAX_INTENSITY });
        map.addSource(reliefSpec.hillshadeSourceId, {
          ...reliefSpec.hillshadeSource,
          maxzoom: DEM_MAX_ZOOM,
        });
        const before = resolveInsertBefore(map.getStyle().layers.map((layer) => layer.id));
        map.addLayer(reliefSpec.colorReliefLayer, before);
        map.addLayer(reliefSpec.hillshadeLayer, before);
      } catch (err: unknown) {
        setStatus({ kind: "error", message: describeError(err) });
        return;
      }
      setStatus({ kind: "ready" });
      onMapReadyRef.current?.(map);
    };
    map.on("style.load", prepare);
    map.on("load", prepare);

    map.on("error", (e) => {
      const message = describeError(e.error);
      setStatus((prev) =>
        // After `load` a bad tile degrades the view but must not blank the map;
        // before it, the style or its sources failed, which is fatal.
        prev.kind === "ready" ? { kind: "ready", degraded: message } : { kind: "error", message }
      );
    });

    return () => {
      alive = false;
      cancelledRef.current = true;
      window.clearTimeout(loadingTimeout);
      mapRef.current = null;
      map.remove();
    };
  }, [spec]);

  // Relief is fixed on at full intensity — a product default, not a user setting. It is
  // re-asserted on the live style once the style is ready; rebuilding the map for it
  // would throw away the loaded tiles.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || status.kind !== "ready") return;
    for (const id of RELIEF_LAYER_IDS) {
      map.setLayoutProperty(id, "visibility", "visible");
    }
    map.setPaintProperty(HILLSHADE_LAYER_ID, "hillshade-exaggeration", MAX_INTENSITY);
  }, [status.kind]);

  const fly = () => {
    const map = mapRef.current;
    if (!map || flying) return;
    setFlying(true);

    const tour = async () => {
      try {
        const fitted = awaitMoveEnd(map);
        map.fitBounds(spec.bounds, { pitch: spec.pitch, padding: 24 });
        await fitted;
        for (const waypoint of spec.flyWaypoints) {
          if (cancelledRef.current || mapRef.current !== map) return;
          await flyLeg(map, waypoint);
        }
      } finally {
        setFlying(false);
      }
    };
    void tour();
  };

  return (
    <div className="chile-map">
      <div ref={containerRef} className="chile-map__canvas" data-testid="chile-map-canvas" />
      {status.kind === "loading" && (
        <p className="chile-map__overlay" role="status">
          Cargando mapa…
        </p>
      )}
      {status.kind === "error" && (
        <div className="chile-map__overlay chile-map__overlay--error" role="alert">
          <p>No se pudo cargar el mapa: {status.message}</p>
          <p>
            Puede que OpenFreeMap o Mapterhorn no respondan: revisa la conexión y recarga la página.
          </p>
        </div>
      )}
      {status.kind === "ready" && (
        <>
          <button type="button" className="chile-map__fly" onClick={fly} disabled={flying}>
            {flying ? "Volando…" : "Volar por Chile"}
          </button>
          {status.degraded !== undefined && (
            <p className="chile-map__degraded" role="status">
              No se cargaron algunos datos del mapa: {status.degraded}
            </p>
          )}
        </>
      )}
    </div>
  );
}
