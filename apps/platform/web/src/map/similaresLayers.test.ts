import { beforeEach, describe, expect, it } from "vitest";

import type { Similar } from "@/api/client";
import {
  clearSimilaresResult,
  drawSimilaresResult,
  SIMILARES_LINES_LAYER_ID,
  SIMILARES_MARKERS_LAYER_ID,
  SIMILARES_SOURCE_ID,
  similaresBounds,
  similaresFeatureCollection,
} from "@/map/similaresLayers";
import { FakeGeoJSONSource, FakeMap } from "@/test/fakeMaplibre";

function similar(overrides: Partial<Similar>): Similar {
  return {
    id_expediente: "2161802015",
    score: 42,
    reasons: [],
    expediente_coverage: "full",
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

interface Feature {
  geometry: { type: string; coordinates: unknown };
  properties: Record<string, unknown>;
}

function features(kind: "marker" | "line", similars: Similar[]): Feature[] {
  const fc = similaresFeatureCollection(CONSULTED, similars);
  return fc.features.filter(
    (f) => (f.properties as Record<string, unknown>).kind === kind
  ) as unknown as Feature[];
}

beforeEach(() => {
  FakeMap.instances.length = 0;
  FakeGeoJSONSource.instances.length = 0;
});

describe("similaresFeatureCollection", () => {
  it("draws one marker per similar at its real coordinates, carrying its coverage", () => {
    const markers = features("marker", [FULL, SIN_EXPEDIENTE]);
    expect(markers.map((m) => m.geometry.coordinates)).toEqual([
      [-70.7, -33.5],
      [-71.1, -34.2],
    ]);
    expect(markers[0]?.properties).toMatchObject({
      kind: "marker",
      id_expediente: "2161802015",
      coverage: "full",
    });
    expect(markers[1]?.properties).toMatchObject({
      kind: "marker",
      id_expediente: "9999999999",
      coverage: "sin_expediente",
    });
  });

  it("draws one line per similar, from the consulted point to the similar", () => {
    const lines = features("line", [FULL, SIN_EXPEDIENTE]);
    expect(lines.map((l) => l.geometry.coordinates)).toEqual([
      [
        [-70.9, -33.1],
        [-70.7, -33.5],
      ],
      [
        [-70.9, -33.1],
        [-71.1, -34.2],
      ],
    ]);
    expect(lines[0]?.properties).toMatchObject({ kind: "line", id_expediente: "2161802015" });
  });

  it("skips a similar without surveyed coordinates: no marker, no line", () => {
    const sinUbicacion = similar({ id_expediente: "5555555555", lon: null, lat: null });
    expect(features("marker", [sinUbicacion])).toEqual([]);
    expect(features("line", [sinUbicacion])).toEqual([]);
  });

  it("skips a similar whose coordinate keys are absent from the payload, as the API sends them", () => {
    const sinClaves = similarWithoutCoordinateKeys();
    expect(features("marker", [sinClaves])).toEqual([]);
    expect(features("line", [sinClaves])).toEqual([]);
  });

  it("is empty when the result is empty", () => {
    const fc = similaresFeatureCollection(CONSULTED, []);
    expect(fc.features).toEqual([]);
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
  it("adds one geojson source and the line and marker layers, then frames the set", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL, SIN_EXPEDIENTE]);

    const source = map.getSource(SIMILARES_SOURCE_ID) as FakeGeoJSONSource;
    expect(source).toBeInstanceOf(FakeGeoJSONSource);
    const layerIds = map.addedLayers.map((entry) => entry.layer.id);
    expect(layerIds).toContain(SIMILARES_LINES_LAYER_ID);
    expect(layerIds).toContain(SIMILARES_MARKERS_LAYER_ID);
    expect(map.fitBoundsCalls).toHaveLength(1);
    expect(map.fitBoundsCalls[0]?.bounds).toEqual([
      [-71.1, -34.2],
      [-70.7, -33.1],
    ]);
  });

  it("replaces the data on a re-run instead of adding again, and re-frames", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL, SIN_EXPEDIENTE]);
    drawSimilaresResult(map as never, { lng: -69.0, lat: -30.0 }, [FULL]);

    // One source ever: the second consulta rewrites it through setData.
    expect(FakeGeoJSONSource.instances).toHaveLength(1);
    const source = map.getSource(SIMILARES_SOURCE_ID) as FakeGeoJSONSource;
    expect(source.setDataCalls).toHaveLength(1);
    const fc = source.data as { features: Feature[] };
    expect(fc.features.filter((f) => f.properties.kind === "marker")).toHaveLength(1);
    expect(map.fitBoundsCalls).toHaveLength(2);
    expect(map.fitBoundsCalls[1]?.bounds).toEqual([
      [-70.7, -33.5],
      [-69.0, -30.0],
    ]);
  });

  it("draws nothing and forces no frame on an empty first result", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, []);

    expect(map.getSource(SIMILARES_SOURCE_ID)).toBeUndefined();
    expect(map.fitBoundsCalls).toHaveLength(0);
  });

  it("draws nothing, never throws and never frames when the similars lack their coordinate keys (HIF-159)", () => {
    const map = new FakeMap({});
    // Before the fix this threw `Invalid LngLat object: (NaN, NaN)` — exactly what hung the
    // consulta in a real browser; the validating fake reproduces it in jsdom.
    expect(() => {
      drawSimilaresResult(map as never, CONSULTED, [similarWithoutCoordinateKeys()]);
    }).not.toThrow();
    expect(map.getSource(SIMILARES_SOURCE_ID)).toBeUndefined();
    expect(map.fitBoundsCalls).toHaveLength(0);
  });

  it("empties the layers when a re-run comes back empty, without a forced frame", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL, SIN_EXPEDIENTE]);
    map.fitBoundsCalls.length = 0;
    drawSimilaresResult(map as never, CONSULTED, []);

    const source = map.getSource(SIMILARES_SOURCE_ID) as FakeGeoJSONSource;
    const fc = source.data as { features: Feature[] };
    expect(fc.features).toEqual([]);
    expect(map.fitBoundsCalls).toHaveLength(0);
  });
});

describe("clearSimilaresResult", () => {
  it("removes both layers and the source", () => {
    const map = new FakeMap({});
    drawSimilaresResult(map as never, CONSULTED, [FULL]);
    clearSimilaresResult(map as never);

    expect(map.removedLayers).toEqual([SIMILARES_MARKERS_LAYER_ID, SIMILARES_LINES_LAYER_ID]);
    expect(map.removedSources).toEqual([SIMILARES_SOURCE_ID]);
    expect(map.getSource(SIMILARES_SOURCE_ID)).toBeUndefined();
  });

  it("is a no-op when nothing was drawn", () => {
    const map = new FakeMap({});
    clearSimilaresResult(map as never);
    expect(map.removedLayers).toEqual([]);
    expect(map.removedSources).toEqual([]);
  });
});
