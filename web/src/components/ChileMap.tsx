import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import "@/map/chile-map.css";
import { buildChileMapStyle, constrainCentreToChile, type FlyWaypoint } from "@/map/mapStyle";
import { ensureMaplibreWorker } from "@/map/worker";

export interface ChileMapProps {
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
export function ChileMap({ onMapReady }: ChileMapProps) {
  const spec = useMemo(() => buildChileMapStyle(), []);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  // The callback can change identity every render; the map must not be rebuilt for it.
  const onMapReadyRef = useRef(onMapReady);
  const cancelledRef = useRef(false);
  const [status, setStatus] = useState<MapStatus>({ kind: "loading" });
  const [flying, setFlying] = useState(false);

  useEffect(() => {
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
        prev.kind === "loading" ? { kind: "error", message: "Timed out loading the basemap" } : prev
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
      });
    } catch (err: unknown) {
      fail(err);
      return;
    }
    mapRef.current = map;

    // Pitch and bearing are already draggable with the right mouse button (or ctrl+drag),
    // but nothing on screen says so. The compass makes it discoverable: drag it to rotate
    // and tilt, click it to face north again.
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true, showCompass: true }));

    map.on("load", () => {
      try {
        map.addSource(spec.terrainSourceId, spec.terrainSource);
        map.setTerrain(spec.terrain);
        map.setSky(spec.sky);
        map.setProjection(spec.projection);
      } catch (err: unknown) {
        setStatus({ kind: "error", message: describeError(err) });
        return;
      }
      setStatus({ kind: "ready" });
      onMapReadyRef.current?.(map);
    });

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
          Loading map…
        </p>
      )}
      {status.kind === "error" && (
        <div className="chile-map__overlay chile-map__overlay--error" role="alert">
          <p>The map could not load: {status.message}</p>
          <p>OpenFreeMap or Mapterhorn may be unreachable — check the connection and reload.</p>
        </div>
      )}
      {status.kind === "ready" && (
        <>
          <button type="button" className="chile-map__fly" onClick={fly} disabled={flying}>
            {flying ? "Flying…" : "Fly Chile"}
          </button>
          {status.degraded !== undefined && (
            <p className="chile-map__degraded" role="status">
              Some map data failed to load: {status.degraded}
            </p>
          )}
        </>
      )}
    </div>
  );
}
