import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChileMap } from "@/components/ChileMap";
import { HILLSHADE_LAYER_ID } from "@/map/relief";
import type { FakeMap } from "@/test/fakeMaplibre";
import { instances } from "@/test/fakeMaplibre";

// `vi.mock` is hoisted above the imports, so the fake is pulled in from inside the factory.
vi.mock("maplibre-gl", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return {
    Map: fake.FakeMap,
    LngLat: fake.FakeLngLat,
    NavigationControl: fake.FakeNavigationControl,
    setWorkerUrl: vi.fn(),
  };
});

function lastMap(): FakeMap {
  const map = instances[instances.length - 1];
  if (!map) throw new Error("expected the component to construct a map");
  return map;
}

/** The zones ICK-17 captured, drawn over the terrain as native MapLibre layers. */
describe("ChileMap environmental zones", () => {
  beforeEach(() => {
    instances.length = 0;
  });

  it("adds the environmental zones as native MapLibre layers, above the relief", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    const added = map.addedLayers.map((entry) => entry.layer.id);
    // Native fill/line, because deck.gl does not drape over MapLibre terrain.
    expect(added).toContain("env-basins-fill");
    expect(added).toContain("env-saturated-zones-line");
    // Order in the *style*, not the order of the calls: the fake models insert-before, so
    // a wrong anchor fails here instead of passing because the calls happened in sequence.
    const order = map.layerOrder;
    expect(order.indexOf("env-basins-fill")).toBeGreaterThan(order.indexOf(HILLSHADE_LAYER_ID));
    expect(order.indexOf("env-saturated-zones-line")).toBeLessThan(order.indexOf("building"));
    expect(map.sources.get("env-basins")).toMatchObject({ type: "geojson" });
  });

  it("hides a zone layer from its toggle without rebuilding the map", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    const built = instances.length;

    // Saturated zones start on; the basins start off.
    fireEvent.click(screen.getByRole("checkbox", { name: /zonas saturadas/i }));

    const hidden = map.layoutCalls.filter((c) => c.value === "none").map((c) => c.id);
    expect(hidden).toContain("env-saturated-zones-fill");
    expect(hidden).toContain("env-saturated-zones-line");
    expect(instances.length).toBe(built);
  });

  it("opens a card for the zone under the click, and closes it again", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    map.rendered = [
      {
        layer: { id: "env-saturated-zones-fill" },
        properties: { name: "Fundicion Hernan Videla Lira", decretos: "D.S. Nº 180 de 1995" },
      },
    ];
    act(() => {
      map.emit("click", { point: { x: 10, y: 10 } });
    });

    const card = screen.getByTestId("zone-card");
    expect(card).toHaveTextContent("Fundicion Hernan Videla Lira");
    expect(card).toHaveTextContent("D.S. Nº 180 de 1995");

    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));
    expect(screen.queryByTestId("zone-card")).not.toBeInTheDocument();
  });

  it("closes the card when its own layer is switched off", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    map.rendered = [
      { layer: { id: "env-saturated-zones-fill" }, properties: { name: "Ventanas" } },
    ];
    act(() => {
      map.emit("click", { point: { x: 1, y: 1 } });
    });
    expect(screen.getByTestId("zone-card")).toBeInTheDocument();

    // A card describing a zone that is no longer drawn is a fact with nothing behind it.
    fireEvent.click(screen.getByRole("checkbox", { name: /zonas saturadas/i }));
    expect(screen.queryByTestId("zone-card")).not.toBeInTheDocument();
  });

  it("leaves the card alone when a different layer is switched off", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    map.rendered = [
      { layer: { id: "env-saturated-zones-fill" }, properties: { name: "Ventanas" } },
    ];
    act(() => {
      map.emit("click", { point: { x: 1, y: 1 } });
    });

    fireEvent.click(screen.getByRole("checkbox", { name: /cuencas/i }));
    expect(screen.getByTestId("zone-card")).toBeInTheDocument();
  });

  it("names the publisher of the data on the card", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    map.rendered = [{ layer: { id: "env-basins-fill" }, properties: { name: "Maipo" } }];
    act(() => {
      map.emit("click", { point: { x: 1, y: 1 } });
    });

    expect(screen.getByTestId("zone-card")).toHaveTextContent("Dirección General de Aguas");
  });

  it("does not open a card when the click lands on the basemap", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    map.rendered = [{ layer: { id: "water" }, properties: { name: "Pacífico" } }];
    act(() => {
      map.emit("click", { point: { x: 10, y: 10 } });
    });

    expect(screen.queryByTestId("zone-card")).not.toBeInTheDocument();
  });
});
