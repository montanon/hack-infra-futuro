import { Badge, type Column } from "@hif/web/ui";

import { ProjectCell } from "./ProjectCell";
import { deadlineText, type WorkspaceRow } from "./rows";
import { stageChip } from "./stages";

/** Proyecto (star, name, instrument, mode, origin), Etapa, Plazo and Te toca. */
export function baseColumns(star: (row: WorkspaceRow) => void): Column<WorkspaceRow>[] {
  return [
    {
      key: "proyecto",
      header: "Proyecto",
      render: (row) => <ProjectCell row={row} star={star} />,
    },
    {
      key: "etapa",
      header: "Etapa",
      render: ({ summary }) => {
        const stage = stageChip(summary.state);
        return (
          <Badge tone={stage.step === undefined ? "neutral" : "info"} dot>
            {stage.step === undefined ? stage.label : `${String(stage.step)}. ${stage.label}`}
          </Badge>
        );
      },
    },
    {
      key: "plazo",
      header: "Plazo",
      render: ({ summary }) => deadlineText(summary) ?? "Sin plazo abierto",
    },
    {
      key: "tetoca",
      header: "Te toca",
      render: ({ move }) =>
        move ? (
          <strong>Te toca: {move.label}</strong>
        ) : move === null ? (
          <span className="hif-workspace__muted">Nada pendiente</span>
        ) : (
          <span className="hif-workspace__muted">Abre el caso para ver</span>
        ),
    },
  ];
}
