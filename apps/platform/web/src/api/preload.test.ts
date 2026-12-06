import { afterEach, describe, expect, it } from "vitest";

import { preloadCrossOrigin } from "./preload";

const links = () => [...document.head.querySelectorAll<HTMLLinkElement>('link[rel="preload"]')];

afterEach(() => {
  for (const link of links()) link.remove();
});

describe("preloadCrossOrigin", () => {
  it("adds one anonymous CORS fetch preload per URL", () => {
    preloadCrossOrigin(["https://tiles.example.org/styles/a", "https://tiles.example.org/planet"]);

    expect(links().map((l) => [l.href, l.as, l.crossOrigin])).toEqual([
      ["https://tiles.example.org/styles/a", "fetch", "anonymous"],
      ["https://tiles.example.org/planet", "fetch", "anonymous"],
    ]);
  });

  it("never preloads the same URL twice, however often the screen opens", () => {
    preloadCrossOrigin(["https://tiles.example.org/styles/a"]);
    preloadCrossOrigin(["https://tiles.example.org/styles/a"]);

    expect(links()).toHaveLength(1);
  });
});
