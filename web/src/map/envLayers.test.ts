import { describe, expect, it } from "vitest";

import {
  ENV_LAYER_STYLES,
  buildEnvLayers,
  envDataUrl,
  envFillLayerId,
  envLayerIds,
  envSourceId,
  pickEnvZone,
  resolveEnvInsertBefore,
} from "./envLayers";

describe("buildEnvLayers", () => {
  it("builds native MapLibre layers, not deck.gl ones", () => {
    // deck.gl's own docs: "deck.gl layers are not draped over MapLibre terrain". A basin
    // drawn with it would float over the Andes, which is where these polygons are.
    for (const spec of buildEnvLayers()) {
      expect(spec.fill.type).toBe("fill");
      expect(spec.line.type).toBe("line");
      expect(spec.source.type).toBe("geojson");
    }
  });

  it("reads each layer from where the capture writes it", () => {
    const [basins] = buildEnvLayers();
    expect(basins!.source).toMatchObject({ data: "/data/env/basins.geojson" });
    expect(envDataUrl("saturated-zones")).toBe("/data/env/saturated-zones.geojson");
  });

  it("points every layer at its own source", () => {
    for (const spec of buildEnvLayers()) {
      expect(spec.fill.source).toBe(spec.sourceId);
      expect(spec.line.source).toBe(spec.sourceId);
      expect(spec.sourceId).toBe(envSourceId(spec.style.key));
    }
  });

  it("keeps the basins quiet and the saturated zones loud", () => {
    const [basins, saturated] = buildEnvLayers();
    // Basins are context; a declared saturated zone is the finding.
    expect(basins!.style.fillOpacity).toBeLessThan(saturated!.style.fillOpacity);
    expect(basins!.fill.paint?.["fill-opacity"]).toBe(basins!.style.fillOpacity);
  });

  it("never fills a zone opaque: the relief underneath has to stay visible", () => {
    for (const spec of buildEnvLayers()) {
      const opacity = spec.fill.paint?.["fill-opacity"] as number;
      expect(opacity).toBeGreaterThan(0);
      expect(opacity).toBeLessThan(0.5);
    }
  });

  it("names a fill and an outline for every layer, in draw order", () => {
    expect(envLayerIds()).toEqual([
      "env-basins-fill",
      "env-basins-line",
      "env-saturated-zones-fill",
      "env-saturated-zones-line",
    ]);
  });
});

describe("resolveEnvInsertBefore", () => {
  const style = ["background", "water", "chile-color-relief", "chile-hillshade", "aeroway_fill"];

  it("puts the zones where the relief went, which lands them just above it", () => {
    // Inserting before the same layer the relief was inserted before leaves the zones
    // over the hillshade and still under the basemap's roads and labels.
    expect(resolveEnvInsertBefore(style, "aeroway_fill")).toBe("aeroway_fill");
  });

  it("appends on top when the style has nothing to sit under", () => {
    expect(resolveEnvInsertBefore(style, undefined)).toBeUndefined();
  });

  it("appends rather than throwing when the relief's anchor is not in this style", () => {
    // `addLayer(layer, "nope")` throws; falling back to the top keeps the map alive.
    expect(resolveEnvInsertBefore(style, "nope")).toBeUndefined();
  });
});

describe("pickEnvZone", () => {
  const feature = (id: string, properties: Record<string, unknown>) => ({
    layer: { id },
    properties,
  });

  it("reads the zone under the cursor, with the facts the capture kept", () => {
    const pick = pickEnvZone([
      feature("env-saturated-zones-fill", {
        name: "Fundicion Hernan Videla Lira",
        saturados: "SO2 (Anhidrido sulfuroso)  diaria",
        decretos: "D.S. Nº 180 de 1995",
      }),
    ]);

    expect(pick).toMatchObject({ layer: "saturated-zones", name: "Fundicion Hernan Videla Lira" });
    expect(pick?.label).toBe("Zonas saturadas");
    // Which pollutant, and the decree that declared it: the legal fact, not a label.
    expect(pick?.details).toEqual([
      ["saturados", "SO2 (Anhidrido sulfuroso)  diaria"],
      ["decretos", "D.S. Nº 180 de 1995"],
    ]);
  });

  it("always names who publishes the data, whatever attributes survived the capture", () => {
    // `details` is whatever the capture kept; provenance cannot depend on that.
    const bare = pickEnvZone([feature(envFillLayerId("basins"), { name: "Maipo" })]);
    expect(bare?.details).toEqual([]);
    expect(bare?.source).toContain("Dirección General de Aguas");
  });

  it("ignores an outline: a one-pixel target whose fill says the same thing", () => {
    expect(pickEnvZone([feature("env-basins-line", { name: "Maipo" })])).toBeNull();
  });

  it("ignores layers that are not ours, so a basemap click does not open a zone", () => {
    expect(pickEnvZone([feature("water", { name: "Pacífico" })])).toBeNull();
    expect(pickEnvZone([])).toBeNull();
  });

  it("takes the topmost zone when two overlap", () => {
    const pick = pickEnvZone([
      feature("env-saturated-zones-fill", { name: "arriba" }),
      feature("env-basins-fill", { name: "abajo" }),
    ]);
    expect(pick?.name).toBe("arriba");
  });

  it("drops blank attributes rather than showing empty rows", () => {
    const pick = pickEnvZone([
      feature(envFillLayerId("basins"), { name: "Maipo", cod_cuen: "", areakm2: null }),
    ]);
    expect(pick?.details).toEqual([]);
  });

  it("survives a feature with no name at all", () => {
    const pick = pickEnvZone([feature(envFillLayerId("basins"), {})]);
    expect(pick?.name).toBe("");
  });
});

describe("ENV_LAYER_STYLES", () => {
  it("covers the layers the capture produced, and nothing it did not", () => {
    // The protected-areas service could not serve its geometry (ICK-17); a style for a
    // layer with no file would ask MapLibre for a 404 on every pan.
    expect(ENV_LAYER_STYLES.map((style) => style.key)).toEqual(["basins", "saturated-zones"]);
  });
});
