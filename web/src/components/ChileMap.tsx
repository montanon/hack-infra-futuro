import { useEffect, useMemo, useRef, useState } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import "@/map/chile-map.css";
import { CameraReadoutPanel } from "@/components/CameraReadoutPanel";
import { EnvZoneCard } from "@/components/EnvZoneCard";
import { EnvZonePanel } from "@/components/EnvZonePanel";
import { describeCamera, type CameraReadout } from "@/map/cameraReadout";
import { buildChileMapStyle, constrainCentreToChile, type FlyWaypoint } from "@/map/mapStyle";
import {
  COLOR_RELIEF_LAYER_ID,
  DEFAULT_INTENSITY,
  HILLSHADE_LAYER_ID,
  MAX_INTENSITY,
  MIN_INTENSITY,
  buildReliefSpec,
  resolveInsertBefore,
} from "@/map/relief";
import {
  ENV_LAYER_STYLES,
  buildEnvLayers,
  envFillLayerId,
  envLineLayerId,
  pickEnvZone,
  resolveEnvInsertBefore,
  type EnvLayerKey,
  type EnvZonePick,
} from "@/map/envLayers";
import { ensureMaplibreWorker } from "@/map/worker";

const RELIEF_LAYER_IDS = [COLOR_RELIEF_LAYER_ID, HILLSHADE_LAYER_ID] as const;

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
  const [relief, setRelief] = useState(true);
  const [intensity, setIntensity] = useState(DEFAULT_INTENSITY);
  const [camera, setCamera] = useState<CameraReadout | null>(null);
  const [zones, setZones] = useState<Set<EnvLayerKey>>(() => new Set(["saturated-zones"]));
  const [picked, setPicked] = useState<EnvZonePick | null>(null);
  // Read when the style loads; the map must not be rebuilt when the slider moves.
  const intensityRef = useRef(intensity);

  useEffect(() => {
    onMapReadyRef.current = onMapReady;
    intensityRef.current = intensity;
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

        // Relief rides on its own DEM source: sharing the terrain one makes MapLibre warn
        // and lowers quality. The tint goes in first so the shading draws on top of it, and
        // both go under the basemap's buildings, roads and labels.
        const reliefSpec = buildReliefSpec({ intensity: intensityRef.current });
        map.addSource(reliefSpec.hillshadeSourceId, reliefSpec.hillshadeSource);
        const before = resolveInsertBefore(map.getStyle().layers.map((layer) => layer.id));
        map.addLayer(reliefSpec.colorReliefLayer, before);
        map.addLayer(reliefSpec.hillshadeLayer, before);

        // Zones go in at the same anchor, which lands them straight above the relief and
        // still under the basemap's roads and labels. Native layers, not deck.gl: deck.gl
        // does not drape over MapLibre terrain, and these polygons sit on the Andes.
        const envBefore = resolveEnvInsertBefore(
          map.getStyle().layers.map((layer) => layer.id),
          before
        );
        for (const zone of buildEnvLayers()) {
          map.addSource(zone.sourceId, zone.source);
          map.addLayer(zone.fill, envBefore);
          map.addLayer(zone.line, envBefore);
        }
      } catch (err: unknown) {
        setStatus({ kind: "error", message: describeError(err) });
        return;
      }
      setStatus({ kind: "ready" });
      onMapReadyRef.current?.(map);
    });

    // The constrain callback is invisible — the map just stops moving. Reading the camera
    // back out after a move is what makes the limits observable.
    //
    // `move` fires continuously through a drag or a flyTo, so the read is coalesced to one
    // per animation frame: rendering terrain and hillshade already competes for the main
    // thread, and a re-render per event would stutter the gesture that caused it.
    let cameraFrame = 0;
    const reportCamera = () => {
      if (cameraFrame) return;
      cameraFrame = requestAnimationFrame(() => {
        cameraFrame = 0;
        if (!alive) return;
        const { lng, lat } = map.getCenter();
        setCamera(
          describeCamera({
            lng,
            lat,
            zoom: map.getZoom(),
            pitch: map.getPitch(),
            bearing: map.getBearing(),
          })
        );
      });
    };
    map.on("move", reportCamera);

    // Zones are picked through MapLibre, not deck.gl: they are MapLibre layers.
    const pickZone = (event: maplibregl.MapMouseEvent) => {
      setPicked(pickEnvZone(map.queryRenderedFeatures(event.point)));
    };
    map.on("click", pickZone);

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
      if (cameraFrame) cancelAnimationFrame(cameraFrame);
      map.off("move", reportCamera);
      map.off("click", pickZone);
      mapRef.current = null;
      map.remove();
    };
  }, [spec]);

  // Toggling and re-shading happen on the live style; rebuilding the map for either
  // would throw away the loaded tiles.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || status.kind !== "ready") return;
    for (const id of RELIEF_LAYER_IDS) {
      map.setLayoutProperty(id, "visibility", relief ? "visible" : "none");
    }
    map.setPaintProperty(HILLSHADE_LAYER_ID, "hillshade-exaggeration", intensity);
  }, [relief, intensity, status.kind]);

  // Zones are toggled on the live style, like the relief.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || status.kind !== "ready") return;
    for (const style of ENV_LAYER_STYLES) {
      const visibility = zones.has(style.key) ? "visible" : "none";
      map.setLayoutProperty(envFillLayerId(style.key), "visibility", visibility);
      map.setLayoutProperty(envLineLayerId(style.key), "visibility", visibility);
    }
    // A card describing a zone that is no longer drawn is a fact with nothing behind it.
    setPicked((current) => (current && !zones.has(current.layer) ? null : current));
  }, [zones, status.kind]);

  const toggleZone = (key: EnvLayerKey) => {
    setZones((current) => {
      const next = new Set(current);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  };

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
          <fieldset className="chile-map__relief">
            <legend>Relief</legend>
            <label>
              <input
                type="checkbox"
                checked={relief}
                onChange={(e) => {
                  setRelief(e.target.checked);
                }}
              />
              Shaded relief
            </label>
            <label>
              Intensity
              <input
                type="range"
                min={MIN_INTENSITY}
                max={MAX_INTENSITY}
                step={0.05}
                value={intensity}
                disabled={!relief}
                onChange={(e) => {
                  setIntensity(Number(e.target.value));
                }}
              />
            </label>
          </fieldset>
          <EnvZonePanel active={zones} onToggle={toggleZone} />
          {picked && (
            <EnvZoneCard
              zone={picked}
              onClose={() => {
                setPicked(null);
              }}
            />
          )}
          {camera && <CameraReadoutPanel camera={camera} />}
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
