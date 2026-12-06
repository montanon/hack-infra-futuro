import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProponentsScreen } from "./ProponentsScreen";

describe("ProponentsScreen", () => {
  it("describes the three steps and says the upload is not built yet", () => {
    render(<ProponentsScreen />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Prepara tu proyecto antes de ingresarlo"
    );
    expect(screen.getByRole("heading", { name: "1. Sube tu borrador" })).toBeInTheDocument();
    expect(screen.getByText("Esta vista está en construcción")).toBeInTheDocument();
  });
});
