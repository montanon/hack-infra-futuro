import { useEffect, useState } from "react";

import type { Map as MaplibreMap } from "maplibre-gl";

/**
 * Checks whether a MapLibre map is already ready to receive interactions. Real MapLibre exposes
 * `loaded()` and `isStyleLoaded()`; existing unit tests pass a partial fake that omits both to
 * stand for an already-loaded map.
 */
function detectMapReady(map: MaplibreMap): boolean {
  const probe: Partial<Pick<MaplibreMap, "loaded" | "isStyleLoaded">> = map;
  if (probe.loaded === undefined && probe.isStyleLoaded === undefined) return true;
  return probe.loaded?.() === true || probe.isStyleLoaded?.() === true;
}

/**
 * Tracks whether `map` has finished its initial basemap load (`style.load` or `load`). When the
 * caller already tracks readiness (e.g. `MapScreen` waiting for `ChileMap`'s `onMapReady`),
 * `readyOverride` takes precedence.
 */
export function useMapReady(map: MaplibreMap, readyOverride?: boolean): boolean {
  const [loadedMap, setLoadedMap] = useState<MaplibreMap | null>(() =>
    detectMapReady(map) ? map : null
  );

  useEffect(() => {
    if (detectMapReady(map)) return undefined;
    const markReady = () => {
      setLoadedMap(map);
    };
    map.on("style.load", markReady);
    map.on("load", markReady);
    return () => {
      map.off("style.load", markReady);
      map.off("load", markReady);
    };
  }, [map]);

  const detected = loadedMap === map || detectMapReady(map);
  return readyOverride ?? detected;
}
