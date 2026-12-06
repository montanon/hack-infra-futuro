import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { GalleryScreen } from "./GalleryScreen";

describe("GalleryScreen", () => {
  it("shows the kit once per theme", () => {
    render(<GalleryScreen />);
    const light = screen.getByRole("region", { name: "Tema claro" });
    const dark = screen.getByRole("region", { name: "Tema oscuro" });
    expect(light).toHaveAttribute("data-theme", "light");
    expect(dark).toHaveAttribute("data-theme", "dark");
    expect(screen.getAllByRole("table", { name: "Tabla" })).toHaveLength(2);
  });
});
