import { useState } from "react";

import type { Map as MaplibreMap } from "maplibre-gl";

import { listItems } from "@/api/client";
import { ChileMap } from "@/components/ChileMap";
import { ItemList } from "@/components/ItemList";
import { ProjectCard } from "@/components/ProjectCard";
import { ProjectOverlay } from "@/components/ProjectOverlay";

import "@/map/projects.css";
import type { ProjectSelection } from "@/map/projectLayers";

const load = () => listItems();

// The 3D Chile map (ICK-13) is the main view, with the deck.gl project layer (ICK-14)
// attached through ChileMap's onMapReady. The items demo stays behind a floating toggle.
export function App() {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [selection, setSelection] = useState<ProjectSelection>({ kind: "none" });
  const [showItems, setShowItems] = useState(false);

  return (
    <main>
      <ChileMap onMapReady={setMap} />
      {map !== null ? <ProjectOverlay map={map} onSelect={setSelection} /> : null}
      <ProjectCard
        selection={selection}
        onClose={() => {
          setSelection({ kind: "none" });
        }}
      />
      <button
        type="button"
        className="app-panel-toggle"
        onClick={() => {
          setShowItems((v) => !v);
        }}
      >
        {showItems ? "Hide items" : "Items"}
      </button>
      {showItems && (
        <aside className="app-panel">
          <ItemList load={load} />
        </aside>
      )}
    </main>
  );
}
