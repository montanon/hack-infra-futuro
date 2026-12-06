// The map inset of the blind test (HIF-246): a small Chile map framed on the subject and its
// precedents. A stretch goal that fails soft: until the map is ready it is invisible, and if it is
// not ready in time (offline, no WebGL) the inset unmounts and the screen goes on without it.
import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Map as MaplibreMap } from "maplibre-gl";
import { useCallback, useEffect, useRef, useState } from "react";

import { ChileMap } from "@/components/ChileMap";

import { createPrecedentLayers, insetBounds } from "./precedentLayers";
import type { PrecedentsFixture } from "./types";
import type { Playback } from "./usePlayback";

/** How long the basemap may take before the inset gives up and leaves the screen. */
export const INSET_TIMEOUT_MS = 12_000;
/** One breath of the subject's halo. */
const PULSE_PERIOD_MS = 1_800;
const FIT = { padding: 36, maxZoom: 10.5, duration: 1_400 };

function reducedMotion(): boolean {
  return (
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

interface PrecedentMapInsetProps {
  fixture: PrecedentsFixture;
  /** Only the phase matters: the precedents show from the funnel on (Nuevo ingreso passes its own). */
  playback: Pick<Playback, "phase">;
}

export function PrecedentMapInset({ fixture, playback }: PrecedentMapInsetProps) {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [gone, setGone] = useState(false);
  const overlayRef = useRef<MapLibreOverlay | null>(null);
  const showPrecedents = playback.phase !== "intro";
  const showRef = useRef(showPrecedents);

  const onMapReady = useCallback((ready: MaplibreMap) => {
    setMap(ready);
  }, []);

  // Not ready in time: leave the screen rather than show a spinner or an error in a corner.
  useEffect(() => {
    if (map !== null) return;
    const timer = window.setTimeout(() => {
      setGone(true);
    }, INSET_TIMEOUT_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [map]);

  // Once ready: the overlay, the frame on the subject and its precedents, and the halo's breath.
  useEffect(() => {
    if (map === null) return;
    const still = reducedMotion();
    let overlay: MapLibreOverlay;
    try {
      overlay = new MapLibreOverlay({ layers: createPrecedentLayers(fixture, 0, showRef.current) });
      map.addControl(overlay);
    } catch {
      queueMicrotask(() => {
        setGone(true);
      });
      return;
    }
    overlayRef.current = overlay;
    const bounds = insetBounds(fixture);
    if (bounds !== null) {
      map.fitBounds(bounds, { ...FIT, pitch: 0, duration: still ? 0 : FIT.duration });
    }
    let frame = 0;
    const start = performance.now();
    const breathe = (now: number) => {
      const pulse = ((now - start) % PULSE_PERIOD_MS) / PULSE_PERIOD_MS;
      overlay.setProps({ layers: createPrecedentLayers(fixture, pulse, showRef.current) });
      frame = window.requestAnimationFrame(breathe);
    };
    if (!still) frame = window.requestAnimationFrame(breathe);
    return () => {
      window.cancelAnimationFrame(frame);
      overlayRef.current = null;
      map.removeControl(overlay);
    };
  }, [map, fixture]);

  // The precedents appear with the funnel (also redrawn here for the still, reduced-motion map).
  useEffect(() => {
    showRef.current = showPrecedents;
    overlayRef.current?.setProps({
      layers: createPrecedentLayers(fixture, 0, showPrecedents),
    });
  }, [showPrecedents, fixture]);

  if (gone) return null;
  const used = fixture.precedents.filter((p) => p.used).length;
  return (
    <figure
      className="hif-precedents-map"
      data-ready={map !== null}
      aria-hidden={map === null || undefined}
    >
      <div className="hif-precedents-map__frame">
        <ChileMap onMapReady={onMapReady} />
      </div>
      <figcaption className="hif-precedents-map__legend">
        <span className="hif-precedents-map__key" data-kind="subject">
          {fixture.subject.name}
        </span>
        {showPrecedents && (
          <span className="hif-precedents-map__key" data-kind="used">
            {used === 1 ? "Precedente usado" : `${String(used)} precedentes usados`}
          </span>
        )}
      </figcaption>
    </figure>
  );
}
