import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FieldReview, type FieldView } from "./FieldReview";
import type { ChapterReview } from "./fieldReviewLogic";
import type { Finding } from "./types";

const covered: Finding = {
  id: "live-R2",
  theme: "normativa",
  status: "cubierto",
  advice: "Acredita el cumplimiento de la norma de ruido.",
  where: "Cap. 2",
  precedent: { expediente: "X", project: "Precedente", problem_id: "R2", quote: "Cita." },
  weight: 1,
};

const show = (review: ChapterReview, liveEnabled: boolean, onRetry?: () => void) => {
  const view: FieldView = { kind: "chapter", review };
  render(
    <FieldReview
      view={view}
      dispositions={{}}
      onDispose={vi.fn()}
      onRetry={onRetry}
      liveEnabled={liveEnabled}
    />
  );
};

describe("FieldReview", () => {
  it("does not read an empty live result as 'no topics' unless the backend says so", () => {
    const onRetry = vi.fn();
    show({ kind: "live", findings: [], model: "m", reason: null }, true, onRetry);
    expect(screen.queryByText(/Sin temas del precedente/)).not.toBeInTheDocument();
    expect(screen.getByText(/no devolvió observaciones utilizables/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("says the precedent has no topics when the backend says so", () => {
    show({ kind: "live", findings: [], model: null, reason: "sin_precedentes" }, true);
    expect(screen.getByText(/Sin temas del precedente para este capítulo/)).toBeInTheDocument();
  });

  it("words an all-covered live result as what the agent saw", () => {
    show({ kind: "live", findings: [covered], model: "m", reason: null }, true);
    expect(screen.getByText("El agente no vio observaciones en este texto")).toBeInTheDocument();
    expect(screen.queryByText(/según precedentes/)).not.toBeInTheDocument();
  });

  it("does not claim live review is disabled when the screen has one", () => {
    show({ kind: "edited" }, true);
    expect(screen.getByText(/Pendiente de revisión en vivo/)).toBeInTheDocument();
    expect(screen.queryByText(/no está habilitada/)).not.toBeInTheDocument();
  });

  it("says live review is disabled when the screen has none", () => {
    show({ kind: "unrecorded" }, false);
    expect(screen.getByText(/no está habilitada en esta demo/)).toBeInTheDocument();
  });
});
