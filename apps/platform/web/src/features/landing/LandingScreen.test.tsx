import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LandingScreen } from "./LandingScreen";

describe("LandingScreen", () => {
  it("says what the platform is and links to the map", () => {
    render(<LandingScreen />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Un mismo proyecto, tres miradas, una sola plataforma"
    );
    expect(screen.getByRole("link", { name: "Explorar el mapa" })).toHaveAttribute(
      "href",
      "?screen=mapa"
    );
  });

  it("shows the three parties as a triad, each linked to its card", () => {
    render(<LandingScreen />);
    const triad = screen.getByRole("figure");
    const corners = within(triad).getAllByRole("link");
    expect(corners.map((l) => l.textContent)).toEqual([
      "Empresas con proyectos",
      "Agentes de gobierno",
      "Ciudadanía",
    ]);
    for (const corner of corners) {
      const id = corner.getAttribute("href")?.slice(1) ?? "";
      expect(document.getElementById(id)).toBeInTheDocument();
    }
    expect(within(triad).getByText("Participación ciudadana")).toBeInTheDocument();
  });

  it("gives each party a card with what it gets", () => {
    render(<LandingScreen />);
    for (const name of ["Empresas con proyectos", "Agentes de gobierno", "Ciudadanía"]) {
      expect(screen.getByRole("heading", { level: 3, name })).toBeInTheDocument();
    }
    expect(screen.getByText("Los proyectos de tu comuna en un mapa.")).toBeInTheDocument();
  });

  it("promises only what ships: the legal source of each step, no AI agent", () => {
    render(<LandingScreen />);
    expect(screen.getByText("Cada paso cita su ley")).toBeInTheDocument();
    expect(screen.queryByText(/un agente que/i)).not.toBeInTheDocument();
  });

  it("says it sends nothing to the SEIA", () => {
    render(<LandingScreen />);
    expect(screen.getByText(/No envía nada al SEIA/)).toBeInTheDocument();
  });
});
