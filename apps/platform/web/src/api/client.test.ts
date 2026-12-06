import { beforeEach, describe, expect, it, vi } from "vitest";

import { getProject, listMapProjects } from "./client";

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
