import { beforeEach, describe, expect, it, vi } from "vitest";

import { LineLayer, ScatterplotLayer } from "@deck.gl/layers";

import type { Similar } from "@/api/client";
import type { Project } from "@/map/project";
import { POINT_RADIUS_PIXELS, POINT_ZOOM, createProjectLayers } from "@/map/projectLayers";
import {
  clearSimilaresResult,
  createSimilaresLayers,
  drawSimilaresResult,
  SIMILARES_LINES_LAYER_ID,
  SIMILARES_MARKERS_LAYER_ID,
  similaresBounds,
} from "@/map/similaresLayers";
import { FakeMap, FakeMapLibreOverlay } from "@/test/fakeMaplibre";

// deck.gl's overlay needs WebGL; the fake keeps the layers it is handed.
vi.mock("@deck.gl/maplibre", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return { MapLibreOverlay: fake.FakeMapLibreOverlay };
});

function similar(overrides: Partial<Similar>): Similar {
  return {
    id_expediente: "2161802015",
    score: 42,
    reasons: [],
    expediente_coverage: "full",
    index_documents: 0,
    documents: [],
    fetch_status: null,
    estado: null,
    lon: -70.7,
    lat: -33.5,
    expediente: null,
    ...overrides,
  };
}

/**
 * A similar exactly as the wire delivers it when the row has no surveyed location: the API
 * omits the `lon`/`lat` keys altogether, so at runtime they are `undefined`, not `null`
 * (verified against the live API in HIF-159).
 */
function similarWithoutCoordinateKeys(): Similar {
  return JSON.parse(
    '{"id_expediente":"5555555555","score":10,"reasons":[],"expediente_coverage":"sin_expediente","estado":null,"expediente":null}'
  ) as Similar;
}

const CONSULTED = { lng: -70.9, lat: -33.1 };

const FULL = similar({
  id_expediente: "2161802015",
  expediente_coverage: "full",
  lon: -70.7,
  lat: -33.5,
});
const SIN_EXPEDIENTE = similar({
  id_expediente: "9999999999",
  expediente_coverage: "sin_expediente",
  lon: -71.1,
  lat: -34.2,
});

type Accessor = (object: unknown, info: { index: number }) => unknown;

/** Layer props as plain values: deck.gl types accessors against each layer's own data type. */
function props(layer: unknown): Record<string, unknown> {
  if (!(layer instanceof ScatterplotLayer) && !(layer instanceof LineLayer))
    throw new Error("expected a deck.gl scatterplot or line layer");
  return layer.props as Record<string, unknown>;
}

/** Evaluates a constant-or-accessor prop for each datum, the way deck.gl does. */
function evaluate(layer: unknown, name: string): unknown[] {
  const p = props(layer);
  const data = p.data as unknown[];
  const value = p[name];
  return data.map((d, index) =>
    typeof value === "function" ? (value as Accessor)(d, { index }) : value
  );
}

function markersOf(layers: unknown[]): unknown {
  const layer = layers.find((l) => props(l).id === SIMILARES_MARKERS_LAYER_ID);
  if (layer === undefined) throw new Error("no similares markers layer");
  return layer;
}

function linesOf(layers: unknown[]): unknown {
  const layer = layers.find((l) => props(l).id === SIMILARES_LINES_LAYER_ID);
  if (layer === undefined) throw new Error("no similares lines layer");
  return layer;
}

/** The inventory project that sits where FULL sits: the same coordinates, as the dataset has them. */
const SAME_PROJECT: Project = {
  id: 1,
  name: "Proyecto en el inventario",
  comuna: "San Bernardo",
  position: [-70.7, -33.5],
  status: "aprobado",
  sector: "Energía",
  instrument: "EIA",
  year: 2020,
  seiaId: 1,
};

function inventoryPointLayer(): unknown {
  const layers = createProjectLayers([SAME_PROJECT], "points", POINT_ZOOM);
  const layer = layers.find((l) => l.id === "projects-points");
  if (layer === undefined) throw new Error("no inventory points layer");
  return layer;
}

function overlayOn(map: FakeMap): FakeMapLibreOverlay {
  const overlay = map.controls.find((c) => c instanceof FakeMapLibreOverlay);
  if (overlay === undefined) throw new Error("no deck.gl overlay on the map");
  return overlay;
}

beforeEach(() => {
  FakeMap.instances.length = 0;
  FakeMapLibreOverlay.instances.length = 0;
});

describe("the similar marker and the inventory point (HIF-188)", () => {
  // MapLibre drapes its own circle layers on the 3D terrain while the inventory is a deck.gl
  // layer drawn on the overlay's plane: with pitch and relief the two separated by pixels,
  // mostly upwards. The marker has to be drawn by the same engine, with the same alignment.
  it("draws the marker as a deck.gl scatterplot, like the inventory, with the same alignment props", () => {
    const marker = markersOf(createSimilaresLayers(CONSULTED, [FULL]));
    const inventory = inventoryPointLayer();
    expect(marker).toBeInstanceOf(ScatterplotLayer);
    for (const name of [
      "radiusUnits",
      "lineWidthUnits",
      "billboard",
      "coordinateSystem",
      "coordinateOrigin",
      "modelMatrix",
      "wrapLongitude",
    ]) {
      expect({ [name]: props(marker)[name] }).toEqual({ [name]: props(inventory)[name] });
    }
  });

  it("puts the marker at exactly the inventory point's position, on the same plane", () => {
    const marker = markersOf(createSimilaresLayers(CONSULTED, [FULL]));
    expect(evaluate(marker, "getPosition")).toEqual(evaluate(inventoryPointLayer(), "getPosition"));
  });

  it("is a ring around the point: no fill, a stroke, a radius larger than the point's", () => {
    const marker = markersOf(createSimilaresLayers(CONSULTED, [FULL, SIN_EXPEDIENTE]));
    expect(props(marker).filled).toBe(false);
    expect(props(marker).stroked).toBe(true);
    for (const radius of evaluate(marker, "getRadius"))
      expect(radius).toBeGreaterThan(POINT_RADIUS_PIXELS);
  });

  it("is never picked: a click on the ring reaches the inventory point under it", () => {
    const marker = markersOf(createSimilaresLayers(CONSULTED, [FULL]));
    expect(props(marker).pickable).toBe(false);
  });
});

describe("createSimilaresLayers", () => {
  it("draws one marker per similar at its real coordinates, carrying its coverage", () => {
    const marker = markersOf(createSimilaresLayers(CONSULTED, [FULL, SIN_EXPEDIENTE]));
    expect(evaluate(marker, "getPosition")).toEqual([
      [-70.7, -33.5],
      [-71.1, -34.2],
    ]);
    expect(props(marker).data).toMatchObject([
      { id_expediente: "2161802015", coverage: "full" },
      { id_expediente: "9999999999", coverage: "sin_expediente" },
    ]);
  });

  it("styles full coverage as highlighted and sin_expediente as muted", () => {
    const marker = markersOf(createSimilaresLayers(CONSULTED, [FULL, SIN_EXPEDIENTE]));
    const [fullColor, mutedColor] = evaluate(marker, "getLineColor") as number[][];
    expect(fullColor).not.toEqual(mutedColor);
    const [fullWidth, mutedWidth] = evaluate(marker, "getLineWidth") as number[];
    expect(fullWidth).toBeGreaterThan(mutedWidth ?? Infinity);
  });

  it("draws one line per similar, from the consulted point to the similar's ring", () => {
    const lines = linesOf(createSimilaresLayers(CONSULTED, [FULL, SIN_EXPEDIENTE]));
    expect(lines).toBeInstanceOf(LineLayer);
    expect(evaluate(lines, "getSourcePosition")).toEqual([
      [-70.9, -33.1, 0],
      [-70.9, -33.1, 0],
    ]);
    expect(evaluate(lines, "getTargetPosition")).toEqual([
      [-70.7, -33.5],
      [-71.1, -34.2],
    ]);
  });

  it("lifts the line's start to the consulted point's terrain height, where the pin stands", () => {
    const lines = linesOf(createSimilaresLayers(CONSULTED, [FULL], 840));
    expect(evaluate(lines, "getSourcePosition")).toEqual([[-70.9, -33.1, 840]]);
  });

  it("skips a similar without surveyed coordinates: no marker, no line", () => {
    const sinUbicacion = similar({ id_expediente: "5555555555", lon: null, lat: null });
    const layers = createSimilaresLayers(CONSULTED, [sinUbicacion, similarWithoutCoordinateKeys()]);
    expect(props(markersOf(layers)).data).toEqual([]);
    expect(props(linesOf(layers)).data).toEqual([]);
  });
});

describe("similaresBounds", () => {
  it("encompasses the consulted point and every located similar", () => {
    expect(similaresBounds(CONSULTED, [FULL, SIN_EXPEDIENTE])).toEqual([
      [-71.1, -34.2],
      [-70.7, -33.1],
    ]);
  });

  it("is null when no similar has coordinates: a lone point forces no frame", () => {
    expect(similaresBounds(CONSULTED, [])).toBeNull();
    expect(similaresBounds(CONSULTED, [similar({ lon: null, lat: null })])).toBeNull();
  });

  it("is null when the only similar's coordinate keys are absent: never a NaN frame", () => {
    expect(similaresBounds(CONSULTED, [similarWithoutCoordinateKeys()])).toBeNull();
  });
});

describe("drawSimilaresResult", () => {
  it("draws through a deck.gl overlay, not MapLibre layers, then frames the set", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL, SIN_EXPEDIENTE]);

    expect(map.addedLayers).toEqual([]);
    expect(map.sources.size).toBe(0);
    const layers = overlayOn(map).layers;
    expect(evaluate(markersOf(layers), "getPosition")).toHaveLength(2);
    expect(evaluate(linesOf(layers), "getTargetPosition")).toHaveLength(2);
    expect(map.fitBoundsCalls).toHaveLength(1);
    expect(map.fitBoundsCalls[0]?.bounds).toEqual([
      [-71.1, -34.2],
      [-70.7, -33.1],
    ]);
  });

  it("starts the lines at the terrain height MapLibre reports for the consulted point", () => {
    const map = new FakeMap({});
    map.terrainElevation = 612.5;
    drawSimilaresResult(map as never, CONSULTED, [FULL]);
    expect(evaluate(linesOf(overlayOn(map).layers), "getSourcePosition")).toEqual([
      [-70.9, -33.1, 612.5],
    ]);
  });

  it("replaces the layers on a re-run instead of adding a second overlay, and re-frames", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL, SIN_EXPEDIENTE]);
    drawSimilaresResult(map as never, { lng: -69.0, lat: -30.0 }, [FULL]);

    expect(FakeMapLibreOverlay.instances).toHaveLength(1);
    expect(evaluate(markersOf(overlayOn(map).layers), "getPosition")).toEqual([[-70.7, -33.5]]);
    expect(map.fitBoundsCalls).toHaveLength(2);
    expect(map.fitBoundsCalls[1]?.bounds).toEqual([
      [-70.7, -33.5],
      [-69.0, -30.0],
    ]);
  });

  it("draws nothing and forces no frame on an empty first result", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, []);

    expect(map.controls).toEqual([]);
    expect(map.fitBoundsCalls).toHaveLength(0);
  });

  it("draws nothing, never throws and never frames when the similars lack their coordinate keys (HIF-159)", () => {
    const map = new FakeMap({});
    expect(() => {
      drawSimilaresResult(map as never, CONSULTED, [similarWithoutCoordinateKeys()]);
    }).not.toThrow();
    expect(map.controls).toEqual([]);
    expect(map.fitBoundsCalls).toHaveLength(0);
  });

  it("empties the layers when a re-run comes back empty, without a forced frame", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL, SIN_EXPEDIENTE]);
    map.fitBoundsCalls.length = 0;
    drawSimilaresResult(map as never, CONSULTED, []);

    expect(props(markersOf(overlayOn(map).layers)).data).toEqual([]);
    expect(map.fitBoundsCalls).toHaveLength(0);
  });
});

describe("clearSimilaresResult", () => {
  it("takes the overlay off the map", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL]);
    clearSimilaresResult(map as never);

    expect(map.controls).toEqual([]);
  });

  it("adds a fresh overlay on the next consulta after a clear", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL]);
    clearSimilaresResult(map as never);
    drawSimilaresResult(map as never, CONSULTED, [FULL]);

    expect(map.controls).toHaveLength(1);
    expect(evaluate(markersOf(overlayOn(map).layers), "getPosition")).toEqual([[-70.7, -33.5]]);
  });

  it("is a no-op when nothing was drawn", () => {
    const map = new FakeMap({});
    expect(() => {
      clearSimilaresResult(map as never);
    }).not.toThrow();
    expect(map.controls).toEqual([]);
  });
});
