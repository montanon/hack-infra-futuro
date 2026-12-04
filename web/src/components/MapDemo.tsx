import { useEffect, useRef, useState } from "react";

import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

import { ProjectCard } from "@/components/ProjectCard";
import { ProjectOverlay } from "@/components/ProjectOverlay";
import type { ProjectSelection } from "@/map/projectLayers";

import "./map-demo.css";

/**
 * Standalone verification host for the deck.gl project layer (ICK-14): mounts a bare
 * maplibre map centered on Chile and wires ProjectOverlay → ProjectCard. The real
 * ChileMap (ICK-13) replaces this host after merge; it only needs the same two props.
 */
export function MapDemo() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [map, setMap] = useState<maplibregl.Map | null>(null);
  const [selection, setSelection] = useState<ProjectSelection>({ kind: "none" });

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const instance = new maplibregl.Map({
      container,
      style: "https://tiles.openfreemap.org/styles/liberty",
      center: [-70.6, -35.5],
      zoom: 4.1,
    });
    setMap(instance);
    return () => {
      setMap(null);
      instance.remove();
    };
  }, []);

  return (
    <div className="map-demo">
      <div ref={containerRef} className="map-demo-canvas" data-testid="map-canvas" />
      {map ? <ProjectOverlay map={map} onSelect={setSelection} /> : null}
      <ProjectCard
        selection={selection}
        onClose={() => {
          setSelection({ kind: "none" });
        }}
      />
    </div>
  );
}
