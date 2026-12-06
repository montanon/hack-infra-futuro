import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import fixtureJson from "./fixture.json";
import { ReviewScreen } from "./ReviewScreen";
import type { PrecedentsFixture } from "./types";

const fixture = fixtureJson as PrecedentsFixture;
const MARK = { name: "Marcar como lista para presentar" };

describe("ReviewScreen", () => {
  beforeEach(() => {
    localStorage.clear();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("opens on the hero and skips to the verdict on demand", () => {
    render(<ReviewScreen fixture={fixture} map={false} />);
    expect(screen.queryByRole("button", MARK)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Saltar al resultado" }));
    expect(screen.getByRole("button", MARK)).toBeDisabled();
  });

  it("scrolls the verdict's controls into view when the replay reaches it", () => {
    const scroll = vi.fn<(this: Element, arg?: ScrollIntoViewOptions) => void>();
    vi.stubGlobal("matchMedia", () => ({ matches: false }));
    const original = Object.getOwnPropertyDescriptor(Element.prototype, "scrollIntoView");
    Object.defineProperty(Element.prototype, "scrollIntoView", {
      configurable: true,
      value: scroll,
    });
    try {
      render(<ReviewScreen fixture={fixture} map={false} />);
      fireEvent.click(screen.getByRole("button", { name: "Saltar al resultado" }));
      const target = screen.getByRole("button", MARK).parentElement;
      expect(scroll.mock.contexts).toContain(target);
      expect(scroll).toHaveBeenLastCalledWith({ block: "start", behavior: "smooth" });
    } finally {
      if (original === undefined) Reflect.deleteProperty(Element.prototype, "scrollIntoView");
      else Object.defineProperty(Element.prototype, "scrollIntoView", original);
    }
  });

  it("with reduced motion starts at the verdict, and marks the DIA once every note is answered", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce") }));
    render(<ReviewScreen fixture={fixture} map={false} />);
    expect(screen.getByRole("button", MARK)).toBeDisabled();

    // Only the not-found topics gate the filing: answer just those.
    fireEvent.click(screen.getByRole("button", { name: /^No encontrado/ }));
    const nextOpen = () => screen.queryAllByRole("button", { name: "Revisado" })[0];
    for (let note = nextOpen(); note !== undefined; note = nextOpen()) fireEvent.click(note);
    fireEvent.click(screen.getByRole("button", MARK));

    expect(screen.getByText("Lista para presentar.")).toBeInTheDocument();
    expect(screen.getByText("Tu autorrevisión viajará adjunta.")).toBeInTheDocument();
    expect(screen.queryByRole("button", MARK)).not.toBeInTheDocument();
  }, 20_000); // Answers every not-found note through the DOM: slow on a loaded machine.
});
