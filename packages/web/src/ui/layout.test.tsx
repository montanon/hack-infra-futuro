// The page frame of the role screens: a header with its trail and actions, and main plus rail.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Button, PageHeader, TwoColumn } from ".";

describe("PageHeader", () => {
  it("renders the title as the page's heading, its context line and its actions", () => {
    render(
      <PageHeader
        title="Kimal – Lo Aguirre"
        context="EIA · 5 regiones · Simulación"
        actions={<Button>Seguir</Button>}
      />
    );
    expect(screen.getByRole("heading", { level: 1, name: "Kimal – Lo Aguirre" })).toBeVisible();
    expect(screen.getByText("EIA · 5 regiones · Simulación")).toBeVisible();
    expect(screen.getByRole("button", { name: "Seguir" })).toBeVisible();
  });

  it("names the trail as navigation, links each crumb and runs a crumb's click", () => {
    const onClick = vi.fn();
    render(
      <PageHeader
        title="Kimal"
        breadcrumb={[
          { label: "Inicio", href: "?screen=inicio" },
          { label: "Proyectos", onClick },
        ]}
      />
    );
    const trail = screen.getByRole("navigation", { name: "Ruta" });
    expect(within(trail).getByRole("link", { name: "Inicio" })).toHaveAttribute(
      "href",
      "?screen=inicio"
    );
    fireEvent.click(within(trail).getByRole("button", { name: "Proyectos" }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("shows no trail and no actions when it has none", () => {
    render(<PageHeader title="Casos" />);
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("TwoColumn", () => {
  it("puts the rail in a named complementary region beside the main column", () => {
    render(<TwoColumn main={<p>principal</p>} rail={<p>plazos</p>} railLabel="Ficha del caso" />);
    const rail = screen.getByRole("complementary", { name: "Ficha del caso" });
    expect(rail).toHaveTextContent("plazos");
    expect(screen.getByText("principal").closest(".hif-two-column")).toHaveAttribute(
      "data-rail",
      "true"
    );
  });

  it("gives the main column the whole width when there is no rail", () => {
    render(<TwoColumn main={<p>principal</p>} rail={null} />);
    expect(screen.queryByRole("complementary")).toBeNull();
    expect(screen.getByText("principal").closest(".hif-two-column")).toHaveAttribute(
      "data-rail",
      "false"
    );
  });
});
