import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Case, Icsara, ParticipationWindow } from "./data";
import { FILED } from "./fixtures";
import { IcsaraObservations } from "./IcsaraObservations";

const issued = (seq: number): Case["history"][number] => ({
  seq,
  kind: "step",
  event: "issue_icsara",
  actor: "sea",
  from_state: "admitted",
  to_state: "awaiting_adenda",
  legal_source: "Fuente de prueba",
  guards: [],
  inferred: false,
  kernel_sha256: "0".repeat(64),
  occurred_at: null,
  recorded_at: "2026-12-05T12:00:00Z",
});

/** Synthetic ICSARA: numbering only, as the public deployment loads it. */
const ROUND_1: Icsara = {
  id: 11,
  sequence: 1,
  kind: "icsara",
  answer_due_on: "2027-01-12",
  observations: [
    {
      id: 1,
      obs_key: "R1-C1-001",
      chapter_no: "1",
      chapter_title: "Descripción",
      number: "1",
      text: null,
    },
    {
      id: 2,
      obs_key: "R1-C1-002",
      chapter_no: "1",
      chapter_title: "Descripción",
      number: "2",
      text: null,
    },
    {
      id: 3,
      obs_key: "R1-C2-001",
      chapter_no: "2",
      chapter_title: null,
      number: "3",
      text: "Texto de prueba",
    },
  ],
};
const ROUND_2: Icsara = {
  ...ROUND_1,
  id: 12,
  sequence: 2,
  kind: "complementario",
  observations: [],
};

const PAC: ParticipationWindow = {
  id: 7,
  kind: "pac",
  round: 1,
  status: "closed",
  opens_on: "2023-05-01",
  closes_on: "2023-07-24",
  closed_by_sea: false,
  observations: 23,
};

describe("IcsaraObservations", () => {
  it("shows the issued round's observations by chapter, numbering only where the text is not loaded", () => {
    render(
      <IcsaraObservations
        simulation
        history={[issued(2)]}
        icsaras={[ROUND_1, ROUND_2]}
        expedienteUrl="https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=1"
      />
    );

    expect(screen.getByText("3 observaciones cargadas")).toBeInTheDocument();
    const chapter = screen.getByRole("list", { name: "Capítulo 1 · Descripción" });
    expect(
      within(chapter).getByText("Observación N° 1 · Capítulo 1 · Descripción")
    ).toBeInTheDocument();
    const links = within(chapter).getAllByRole("link", { name: "ver el ICSARA en el expediente" });
    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute(
      "href",
      "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=1"
    );
    expect(screen.getByText("Texto de prueba")).toBeInTheDocument();
    // Only one ICSARA was issued in this case: the second round is not shown.
    expect(screen.queryByRole("region", { name: /complementario/ })).not.toBeInTheDocument();
  });

  it("shows nothing of the project's ICSARAs before the SEA issues one in the case", () => {
    render(<IcsaraObservations simulation history={FILED.history} icsaras={[ROUND_1]} />);

    expect(screen.getByText("El SEA aún no emite un ICSARA en este caso.")).toBeInTheDocument();
    expect(screen.queryByText(/Observación N°/)).not.toBeInTheDocument();
  });

  it("shows every ICSARA of a real case, which has no kernel steps of its own", () => {
    // A replay opens at its SEIA state: its history is only the assumption row.
    render(
      <IcsaraObservations simulation={false} history={FILED.history} icsaras={[ROUND_2, ROUND_1]} />
    );

    expect(
      screen.queryByText("El SEA aún no emite un ICSARA en este caso.")
    ).not.toBeInTheDocument();
    expect(screen.getByText("3 observaciones cargadas")).toBeInTheDocument();
    expect(screen.getByText("Observación N° 1 · Capítulo 1 · Descripción")).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "ICSARA complementario (ronda 2)" })
    ).toBeInTheDocument();
  });

  it("says a real case without ICSARAs has none yet", () => {
    render(<IcsaraObservations simulation={false} history={FILED.history} icsaras={[]} />);

    expect(screen.getByText("El SEA aún no emite un ICSARA en este caso.")).toBeInTheDocument();
  });

  it("says a round without loaded observations points to the expediente", () => {
    render(
      <IcsaraObservations
        simulation
        history={[issued(2), issued(3)]}
        icsaras={[ROUND_1, ROUND_2]}
      />
    );

    const second = screen.getByRole("region", { name: "ICSARA complementario (ronda 2)" });
    expect(within(second).getByText(/^0 observaciones cargadas/)).toBeInTheDocument();
    expect(within(second).getByText(/ver el ICSARA en el expediente/)).toBeInTheDocument();
  });

  it("counts the citizen observations each participation window received", () => {
    render(<IcsaraObservations simulation={false} history={[]} icsaras={[]} windows={[PAC]} />);

    const list = screen.getByRole("list", { name: "Observaciones ciudadanas por proceso" });
    expect(list).toHaveTextContent(
      "Participación ciudadana (ronda 1) · cerrada · 23 observaciones ciudadanas recibidas"
    );
  });

  it("leaves out the participation card when the API gives no window", () => {
    render(<IcsaraObservations simulation={false} history={[]} icsaras={[]} />);

    expect(screen.queryByText("Participación ciudadana")).not.toBeInTheDocument();
  });
});
