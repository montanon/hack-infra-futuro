import { useState } from "react";

import { listItems } from "@/api/client";
import { ChileMap } from "@/components/ChileMap";
import { ItemList } from "@/components/ItemList";

const load = () => listItems();

// The 3D Chile map (ICK-13 spike) is the main view; the items demo stays around
// behind a floating toggle so both keep working.
export function App() {
  const [showItems, setShowItems] = useState(false);

  return (
    <main>
      <ChileMap />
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
