import { renderWithQuery } from "@hif/web/testing";
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CaseMoves } from "./CaseMoves";

vi.mock("@/api/client", () => ({
  applyCaseEvent: vi.fn(),
  getCase: vi.fn(),
  newIdempotencyKey: vi.fn(() => "key-1"),
}));

describe("CaseMoves", () => {
  it("names a move and what it still waits on in Spanish, never by the kernel's id", () => {
    renderWithQuery(
      <CaseMoves
        caseId={4}
        actor="sea"
        moves={[
          {
            event: "open_pcpi",
            to_state: "admitted",
            legal_source: "Fuente de prueba D",
            missing_guards: ["participation_closed", "indigenous_directly_affected"],
            inferred: false,
          },
        ]}
      />
    );

    expect(
      screen.getByRole("button", { name: "Abrir consulta indígena (PCPI)" })
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Falta acreditar: que se cierre la participación ciudadana, que haya comunidades indígenas directamente afectadas"
      )
    ).toBeInTheDocument();
    expect(screen.queryByText(/open_pcpi|participation_closed/)).not.toBeInTheDocument();
  });
});
