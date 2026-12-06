import { createQueryClient } from "@hif/web/query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { type MapRow, mapColumns } from "@/test/mapColumns";

import { basemapPreloads } from "@/map/mapStyle";

import {
  CHILE,
  decodeMapProjects,
  mapProjectsQuery,
  prefetchMap,
  prefetchMapProjects,
} from "./data";

const api = vi.hoisted(() => ({ listMapProjects: vi.fn() }));
vi.mock("@/api/client", () => api);

const ROW: MapRow = {
  id: 7,
  seia_id: 2160211381,
  name: "Parque Solar Norte",
  lon: -70.6,
  lat: -33.4,
  instrument: "DIA",
  listing_status: "Aprobado",
  typology_name: "Centrales generadoras",
  comunas_text: "Santiago",
  filed_year: 2020,
};

describe("decodeMapProjects", () => {
  it("turns the API's columns into one map project each", () => {
    const decoded = decodeMapProjects(mapColumns([ROW], { truncated: true, offshore: 3 }));
    expect(decoded).toEqual({
      projects: [
        {
          id: 7,
          name: "Parque Solar Norte",
          position: [-70.6, -33.4],
          instrument: "DIA",
          status: "aprobado",
          comuna: "Santiago",
          sector: "Centrales generadoras",
          year: 2020,
          seiaId: 2160211381,
        },
      ],
      truncated: true,
      offshore: 3,
    });
  });

  it("reads every project's dictionary entry, shared or not, in order", () => {
    const rows = [
      ROW,
      { ...ROW, id: 8, listing_status: "Rechazado", typology_name: "Minería" },
      { ...ROW, id: 9 },
    ];
    const { projects } = decodeMapProjects(mapColumns(rows));
    expect(projects.map((p) => [p.id, p.status, p.sector])).toEqual([
      [7, "aprobado", "Centrales generadoras"],
      [8, "no_aprobado", "Minería"],
      [9, "aprobado", "Centrales generadoras"],
    ]);
  });

  it("puts only the statuses the legend names in the no-aprobado bucket", () => {
    const status = (listing_status: string | null) =>
      decodeMapProjects(mapColumns([{ ...ROW, listing_status }])).projects[0]?.status;
    expect(status("Desistido")).toBe("no_aprobado");
    expect(status("No Admitido a Tramitación")).toBe("no_aprobado");
    expect(status("En Calificación")).toBe("en_calificacion");
    expect(status("Caducado")).toBe("unknown");
    expect(status(null)).toBe("unknown");
  });

  it("keeps what e-SEIA leaves empty as unknown, never a guess", () => {
    const row = { ...ROW, instrument: null, filed_year: null, comunas_text: null, seia_id: null };
    const [p] = decodeMapProjects(mapColumns([row])).projects;
    expect([p?.instrument, p?.year, p?.comuna, p?.seiaId]).toEqual([null, null, null, null]);
  });

  it("drops an instrument the map has no symbol for", () => {
    const [p] = decodeMapProjects(mapColumns([{ ...ROW, instrument: "Otro" }])).projects;
    expect(p?.instrument).toBeNull();
  });

  it("fails loudly on a column of the wrong length instead of drawing a shifted map", () => {
    const broken = { ...mapColumns([ROW, { ...ROW, id: 8 }]), lat: [-33.4] };
    expect(() => decodeMapProjects(broken)).toThrow(/incompleta \(columna lat\)/);
  });

  it("fails loudly on a code outside its dictionary", () => {
    const columns = mapColumns([ROW]);
    const broken = { ...columns, typology_name: { values: [], codes: [0] } };
    expect(() => decodeMapProjects(broken)).toThrow(/columna typology_name/);
  });

  it("fails loudly when a dictionary column has too few codes", () => {
    const broken = { ...mapColumns([ROW]), listing_status: { values: ["Aprobado"], codes: [] } };
    expect(() => decodeMapProjects(broken)).toThrow(/columna listing_status/);
  });
});

describe("prefetchMapProjects", () => {
  beforeEach(() => {
    api.listMapProjects.mockReset();
  });

  it("asks for all of Chile once and leaves the answer where the screen's query reads it", async () => {
    api.listMapProjects.mockResolvedValue(mapColumns([ROW]));
    const client = createQueryClient({ retry: false });

    await prefetchMapProjects(client);
    await client.query(mapProjectsQuery(CHILE));

    expect(api.listMapProjects).toHaveBeenCalledTimes(1);
    expect(api.listMapProjects).toHaveBeenCalledWith(CHILE);
    expect(client.getQueryData(mapProjectsQuery(CHILE).queryKey)?.projects).toHaveLength(1);
  });

  it("never throws: a failed prefetch leaves the screen's own query to show the error", async () => {
    api.listMapProjects.mockRejectedValue(new Error("down"));
    const client = createQueryClient({ retry: false });

    await expect(prefetchMapProjects(client)).resolves.toBeUndefined();
  });
});

describe("prefetchMap", () => {
  it("preloads the basemap's first requests and asks for the projects", async () => {
    api.listMapProjects.mockReset();
    api.listMapProjects.mockResolvedValue(mapColumns([ROW]));

    await prefetchMap(createQueryClient({ retry: false }));

    const preloaded = [...document.head.querySelectorAll<HTMLLinkElement>('link[rel="preload"]')];
    expect(preloaded.map((l) => l.href)).toEqual(basemapPreloads());
    expect(api.listMapProjects).toHaveBeenCalledWith(CHILE);
  });
});
