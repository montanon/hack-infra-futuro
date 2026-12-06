import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ObservationsScreen } from "./ObservationsScreen";

describe("ObservationsScreen", () => {
  it("explains citizen observations and says the form is not built yet", () => {
    render(<ObservationsScreen />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Observaciones ciudadanas");
    expect(screen.getByText(/60 días hábiles/)).toBeInTheDocument();
    expect(screen.getByText("Esta vista está en construcción")).toBeInTheDocument();
  });
});
