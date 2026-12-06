import { afterEach, describe, expect, it, vi } from "vitest";

import { tokenColour } from "./colour";

describe("tokenColour", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    document.documentElement.style.removeProperty("--color-test");
  });

  it("paints the token's computed colour on one pixel and reads it back as rgba", () => {
    document.documentElement.style.setProperty("--color-test", "rgb(10, 20, 30)");
    // jsdom has no canvas: a stand-in pixel records the fill and answers with fixed bytes.
    const fills: string[] = [];
    const pixel = {
      set fillStyle(colour: string) {
        fills.push(colour);
      },
      fillRect: vi.fn(),
      getImageData: () => ({ data: new Uint8ClampedArray([10, 20, 30, 255]) }),
    };
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(
      pixel as unknown as CanvasRenderingContext2D
    );

    expect(tokenColour("--color-test")).toBe("rgba(10, 20, 30, 1)");
    expect(fills).toHaveLength(1);
    expect(document.body.querySelector("span")).toBeNull(); // the probe is gone
  });

  it("refuses to guess when there is no canvas", () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);

    expect(() => tokenColour("--color-brand")).toThrow("No 2D canvas");
  });
});
