import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CasePage, type CaseFrameSlot } from "./CasePage";
import type { Project } from "./data";
import { Resumen } from "./Resumen";
import { CASE, PROJECT } from "./testFixtures";

type Expediente = Project["expedientes"][number];
const [LISTED] = PROJECT.expedientes;
if (LISTED === undefined) throw new Error("the fixture project lists an expediente");

/** A simulation's own expediente on the platform: no listing data, as the API gives it. */
const platform: Expediente = {
  ...LISTED,
  name: "Simulación de la línea",
  seia_id: null,
  instrument: null,
  typology_name: null,
  typology_letter: null,
  titular_name: null,
  investment_usd: null,
  url: null,
};

function show(project: Project | undefined, expedienteName: string | null = null) {
  render(
    <Resumen
      caseData={{ ...CASE, mode: "simulation" }}
      project={project}
      expedienteName={expedienteName}
      windows={[]}
      onParticipate={vi.fn()}
    />
  );
}

const what = () => screen.getByRole("region", { name: "¿Qué es?" });

describe("the vecino's Resumen", () => {
  it("says what the project is from the listed expediente, even in a simulation of its own", () => {
    show(
      {
        ...PROJECT,
        expedientes: [
          platform,
          {
            ...LISTED,
            typology_name: "b.1) Líneas de transmisión eléctrica de alto voltaje",
          },
        ],
      },
      platform.name
    );
    expect(what()).toHaveTextContent(
      "Líneas de transmisión eléctrica de alto voltaje, de Transmisora Sintética S.A. Inversión US$ 1.480 millones."
    );
    expect(what()).toHaveTextContent("Estudio de Impacto Ambiental (EIA)");
    expect(within(what()).getByRole("link", { name: "Ver fuente" })).toHaveAttribute(
      "href",
      "https://seia.sea.gob.cl/expediente/1"
    );
  });

  it("says only the parts it has: a titular and no typology nor investment", () => {
    show({
      ...PROJECT,
      expedientes: [{ ...LISTED, typology_name: null, investment_usd: null }],
    });
    expect(what()).toHaveTextContent("Proyecto de Transmisora Sintética S.A.");
    expect(what()).not.toHaveTextContent("Inversión");
  });

  it("says only the typology when it has no titular", () => {
    show({ ...PROJECT, expedientes: [{ ...LISTED, titular_name: null, investment_usd: null }] });
    expect(what()).toHaveTextContent("Líneas de transmisión eléctrica de alto voltaje.");
    expect(what()).not.toHaveTextContent(", de");
  });

  it("names regions and comunas in title case, the comunas behind a disclosure", () => {
    show({
      ...PROJECT,
      regions: [
        { code: 2, name: "ANTOFAGASTA", roman: "II" },
        { code: 13, name: "METROPOLITANA DE SANTIAGO", roman: "RM" },
      ],
      comunas: [{ cut: "13121", name: "PEDRO AGUIRRE CERDA", region_code: 13 }],
    });
    const where = screen.getByRole("region", { name: "¿Dónde pasa?" });
    expect(where).toHaveTextContent("Antofagasta, Metropolitana de Santiago");
    expect(within(where).getByText("Ver la comuna")).toBeInTheDocument();
    expect(where).toHaveTextContent("Pedro Aguirre Cerda");
    expect(where).not.toHaveTextContent("ANTOFAGASTA");
  });

  it("leaves out what it is when no expediente says anything", () => {
    show({ ...PROJECT, regions: [], comunas: [], expedientes: [platform] }, platform.name);
    expect(screen.queryByRole("region", { name: "¿Qué es?" })).toBeNull();
    expect(screen.queryByRole("region", { name: "¿Dónde pasa?" })).toBeNull();
  });
});

describe("the vecino's case page", () => {
  it("asks the app's frame to keep the project's facts out of the rail: Resumen carries them", () => {
    const frame = vi.fn<CaseFrameSlot>(() => null);
    render(<CasePage caseId={5} onBack={vi.fn()} frame={frame} />);
    expect(frame).toHaveBeenCalledWith(expect.objectContaining({ projectInRail: false }));
  });
});
