import { useState } from "react";

import type { Map as MaplibreMap } from "maplibre-gl";

import { ChileMap } from "@/components/ChileMap";
import { ProjectCard } from "@/components/ProjectCard";
import { ProjectOverlay } from "@/components/ProjectOverlay";
import type { ProjectSelection } from "@/map/projectLayers";

import "@/map/projects.css";

// The 3D Chile map (HIF-8/HIF-54) with the deck.gl project layer attached through ChileMap's
// onMapReady. Its parts still live in components/ and map/ until HIF-78 moves them here.
export function MapScreen() {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [selection, setSelection] = useState<ProjectSelection>({ kind: "none" });

  return (
    <>
      <ChileMap onMapReady={setMap} />
      {map !== null ? <ProjectOverlay map={map} onSelect={setSelection} /> : null}
      <ProjectCard
        selection={selection}
        onClose={() => {
          setSelection({ kind: "none" });
        }}
      />
    </>
  );
}
