import { Badge } from "@hif/web/ui";

import { instrumentOf, modeLabel, originLine, type WorkspaceRow } from "./rows";

/** The star (not on a real expediente), the name, instrument, mode and where the case comes from. */
export function ProjectCell({
  row,
  star,
}: {
  row: WorkspaceRow;
  star: (row: WorkspaceRow) => void;
}) {
  const { summary } = row;
  const name = summary.project.name;
  const instrument = instrumentOf(row.detail);
  const mode = modeLabel(summary);
  const following = row.following === true;
  return (
    <div className="hif-workspace__project">
      {summary.mode !== "replay" && (
        <button
          type="button"
          className="hif-workspace__star"
          aria-pressed={following}
          aria-label={following ? `Dejar de seguir ${name}` : `Seguir ${name}`}
          onClick={() => {
            star(row);
          }}
        >
          <span aria-hidden="true">{following ? "★" : "☆"}</span>
        </button>
      )}
      <div>
        <span className="hif-workspace__name" data-testid="row-name">
          {name}
        </span>
        <div className="hif-workspace__meta">
          {instrument !== null && <Badge>{instrument}</Badge>}
          {mode !== null && (
            <Badge tone={summary.mode === "replay" ? "success" : "warning"}>{mode}</Badge>
          )}
          <span className="hif-workspace__muted">{originLine(summary, row.detail)}</span>
        </div>
      </div>
    </div>
  );
}
