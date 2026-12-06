import { describe, expect, it } from "vitest";

import { fileSize } from "./format";

describe("fileSize", () => {
  it("shows bytes below 1 KB, never 0 KB", () => {
    expect(fileSize(193)).toBe("193 B");
    expect(fileSize(0)).toBe("0 B");
  });

  it("shows KB below 1 MB and MB above", () => {
    expect(fileSize(820 * 1024)).toBe("820 KB");
    expect(fileSize(2.4 * 1024 * 1024)).toBe("2.4 MB");
  });
});
