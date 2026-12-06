import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { IcsaraObservations } from "./IcsaraObservations";

describe("IcsaraObservations", () => {
  it("lists each observation by chapter and number, and marks text not loaded", () => {
    render(
      <IcsaraObservations
        observations={[
          { key: "R1-C1-001", chapter: "I", number: "1", text: "Texto de prueba" },
          { key: "R1-C1-002", chapter: "I", number: "2", text: null },
        ]}
      />
    );

    const table = screen.getByRole("table", { name: "Observaciones del ICSARA" });
    expect(within(table).getByText("Texto de prueba")).toBeInTheDocument();
    expect(within(table).getByText("Texto no cargado")).toBeInTheDocument();
    expect(screen.getByText("2 observaciones")).toBeInTheDocument();
  });

  it("says when the ICSARA has no observations loaded", () => {
    render(<IcsaraObservations observations={[]} />);

    expect(screen.getByText("Este ICSARA aún no tiene observaciones cargadas")).toBeInTheDocument();
  });
});
