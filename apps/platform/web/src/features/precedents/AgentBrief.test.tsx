import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AgentBrief } from "./AgentBrief";
import fixtureJson from "./fixture.json";
import type { PrecedentsFixture } from "./types";

const fixture = fixtureJson as PrecedentsFixture;

describe("AgentBrief", () => {
  it("lists where to start, the precedents and that it is support only", () => {
    render(<AgentBrief fixture={fixture} />);
    expect(screen.getByText("Qué revisar primero")).toBeInTheDocument();
    expect(screen.getByText("Dónde mirar en la DIA")).toBeInTheDocument();
    for (const p of fixture.precedents) expect(screen.getByText(p.name)).toBeInTheDocument();
    expect(
      screen.getByText(
        "Material de apoyo. No sustituye el criterio del evaluador ni los pronunciamientos de los organismos."
      )
    ).toBeInTheDocument();
  });

  it("shows the real case's rounds and days, and hides them when unknown", () => {
    const { subject } = fixture;
    const { unmount } = render(<AgentBrief fixture={fixture} />);
    if (subject.icsara_rounds !== null && subject.days_to_rca !== null) {
      expect(screen.getByText(/^En ST5 real:/)).toHaveTextContent(
        `En ST5 real: ${String(subject.icsara_rounds)} rondas de ICSARA y ${String(subject.days_to_rca)} días hasta la RCA.`
      );
    }
    unmount();
    render(<AgentBrief fixture={{ ...fixture, subject: { ...subject, days_to_rca: null } }} />);
    expect(screen.queryByText("Qué esperar")).not.toBeInTheDocument();
  });
});
