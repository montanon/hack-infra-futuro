import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  getExpediente,
  getProject,
  listCases,
  listIcsaraAnswers,
  listMapProjects,
  listSimilares,
  retryExpedienteFetch,
  saveIcsaraAnswer,
  startSimulation,
} from "./client";

// openapi-fetch keeps the fetch it finds when the client is created, so the stub goes in first.
const fetch = vi.hoisted(() => {
  const stub = vi.fn<(request: Request) => Promise<Response>>();
  vi.stubGlobal("fetch", stub);
  return stub;
});

function answer(status: number, body: unknown) {
  fetch.mockImplementationOnce(() =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      })
    )
  );
}

/** The URL of the request the client sent last. */
function sent() {
  const call = fetch.mock.lastCall;
  if (call === undefined) throw new Error("the client sent no request");
  return new URL(call[0].url);
}

describe("the projects calls", () => {
  beforeEach(() => {
    fetch.mockReset();
  });

  it("asks for the map's projects inside the box", async () => {
    answer(200, { projects: [], truncated: false, offshore: 0 });

    await expect(
      listMapProjects({ west: -110, south: -56.5, east: -66, north: -17 })
    ).resolves.toEqual({ projects: [], truncated: false, offshore: 0 });

    const url = sent();
    expect(url.pathname).toBe("/api/map/projects");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      west: "-110",
      south: "-56.5",
      east: "-66",
      north: "-17",
    });
  });

  it("turns a refused list into an error, not an empty list", async () => {
    answer(422, { detail: [] });

    await expect(listMapProjects({ west: 0, south: 0, east: 1, north: 1 })).rejects.toThrow(
      "No se pudieron cargar los proyectos del mapa."
    );
  });

  it("treats a failure with an empty body as an error too", async () => {
    fetch.mockImplementationOnce(() => Promise.resolve(new Response("", { status: 502 })));

    await expect(listMapProjects({ west: 0, south: 0, east: 1, north: 1 })).rejects.toThrow(
      "No se pudieron cargar los proyectos del mapa."
    );
  });

  it("says a missing project no longer exists, and any other failure that it could not load", async () => {
    answer(404, { detail: "not found" });
    await expect(getProject(7)).rejects.toThrow("Este proyecto ya no existe.");
    expect(sent().pathname).toBe("/api/projects/7");

    answer(500, { detail: "boom" });
    await expect(getProject(7)).rejects.toThrow("No se pudo cargar el proyecto.");
  });
});

describe("the expediente call (HIF-183)", () => {
  beforeEach(() => {
    fetch.mockReset();
  });

  it("returns an expediente without a pack as data, never as an error", async () => {
    const ficha = { expediente: { seia_id: 2160 }, pack: null };
    answer(200, ficha);

    await expect(getExpediente(2160)).resolves.toEqual(ficha);
    expect(sent().pathname).toBe("/api/expedientes/2160");
  });

  it("keeps the not-loaded message for a real 404", async () => {
    answer(404, { detail: "not found" });

    await expect(getExpediente(1)).rejects.toThrow(
      "Este expediente no está cargado en la plataforma."
    );
  });

  it("says the platform could not be reached when the request never got an answer", async () => {
    fetch.mockImplementationOnce(() => Promise.reject(new TypeError("Failed to fetch")));

    const failure = getExpediente(1);
    await expect(failure).rejects.toThrow(/No pudimos conectar con la plataforma/);
    await expect(failure).rejects.not.toThrow(/no está cargado/);
  });

  it("says it could not load the expediente on any other answer", async () => {
    answer(500, { detail: "boom" });

    await expect(getExpediente(1)).rejects.toThrow("No se pudo cargar el expediente.");
  });
});

describe("listCases", () => {
  it("sends the filters, with a default limit", async () => {
    answer(200, []);
    await expect(listCases({ seia_id: 2160211381, mode: "replay" })).resolves.toEqual([]);
    const url = sent();
    expect(url.pathname).toBe("/api/cases");
    expect(url.searchParams.get("seia_id")).toBe("2160211381");
    expect(url.searchParams.get("mode")).toBe("replay");
    expect(url.searchParams.get("limit")).toBe("50");
  });

  it("throws when the API fails", async () => {
    answer(500, {});
    await expect(listCases({ actor: "titular" })).rejects.toThrow(
      "No se pudieron cargar los casos."
    );
  });
});

describe("listSimilares", () => {
  it("turns a failure with an empty body into an error, not an empty report (J-21)", async () => {
    fetch.mockImplementationOnce(() => Promise.resolve(new Response("", { status: 502 })));

    await expect(listSimilares({ lon: -70.6, lat: -33.4, letraTipologia: "x.1" })).rejects.toThrow(
      "No se pudo cargar el informe de proyectos similares"
    );
  });
});

describe("the ICSARA answers calls", () => {
  beforeEach(() => {
    fetch.mockReset();
  });

  const ANSWER = { observation_id: 3, text: "Se adjunta.", updated_at: "2026-12-05T15:00:00Z" };

  it("reads the answers to one ICSARA of the case", async () => {
    answer(200, { answers: [ANSWER] });

    await expect(listIcsaraAnswers(4, 11)).resolves.toEqual([ANSWER]);
    expect(sent().pathname).toBe("/api/cases/4/icsara/11/answers");
  });

  it("saves one observation's answer and returns every answer", async () => {
    answer(200, { answers: [ANSWER] });

    await expect(saveIcsaraAnswer(4, 11, 3, "Se adjunta.")).resolves.toEqual([ANSWER]);
    const request = fetch.mock.lastCall?.[0];
    expect(request?.method).toBe("PUT");
    expect(sent().pathname).toBe("/api/cases/4/icsara/11/answers/3");
    expect(await request?.json()).toEqual({ text: "Se adjunta." });
  });

  it("names the status of a refused read or save", async () => {
    answer(403, {});
    await expect(listIcsaraAnswers(4, 11)).rejects.toThrow("(HTTP 403)");
    answer(409, {});
    await expect(saveIcsaraAnswer(4, 11, 3, "x")).rejects.toThrow("(HTTP 409)");
  });
});

describe("retryExpedienteFetch", () => {
  it("posts to the expediente's fetch endpoint and returns its state", async () => {
    const state = { status: "pending", documents_total: null, documents_done: 0, error: null };
    answer(200, state);

    await expect(retryExpedienteFetch(2160)).resolves.toEqual(state);
    expect(fetch.mock.lastCall?.[0].method).toBe("POST");
    expect(sent().pathname).toBe("/api/expedientes/2160/fetch");
  });

  it("fails when the platform answers an error", async () => {
    answer(404, { detail: "none" });

    await expect(retryExpedienteFetch(1)).rejects.toThrow("No se pudo reintentar");
  });
});

describe("startSimulation", () => {
  beforeEach(() => {
    fetch.mockReset();
  });

  it("sends the click's idempotency key, so a retried click returns the first simulation", async () => {
    const simulation = { id: 90, replay_case_id: 12, state: "admitted", upto_seq: 4 };
    answer(201, simulation);

    await expect(startSimulation(12, 4, "click-1")).resolves.toEqual({ ok: true, simulation });
    const request = fetch.mock.lastCall?.[0];
    expect(sent().pathname).toBe("/api/simulations");
    expect(await request?.json()).toEqual({
      replay_case_id: 12,
      upto_seq: 4,
      idempotency_key: "click-1",
    });
  });
});
