// The filing the evaluador received from "Nuevo ingreso" (HIF-246), read chapter by chapter. The
// agent's column is computed from the recorded run's findings alone; the titular's answers sit
// collapsed beside it as an unverified declaration and never change the order of the rows.
import { Badge, Card, Notice, Table, type Column } from "@hif/web/ui";

import type { Disposition } from "./dispositions";
import type { Submission } from "./submission";
import { chapterAgentRows, plural, type ChapterAgentRow } from "./guideRows";
import type { PrecedentsFixture } from "./types";

import "./guide.css";

const DECLARED: Record<Disposition, string> = {
  revisado: "Lo corrigió",
  descartado: "No aplica",
};

/** The submission's time as Chile reads it; null when the stored value is not a date. */
function receivedAt(iso: string): string | null {
  const time = Date.parse(iso);
  if (Number.isNaN(time)) return null;
  return new Date(time).toLocaleString("es-CL", {
    timeZone: "America/Santiago",
    dateStyle: "long",
    timeStyle: "short",
  });
}

/** The agent's verdict on a chapter: icon + word, never colour alone. */
function AgentStatus({ row }: { row: ChapterAgentRow }) {
  if (row.noEncontrado > 0) {
    return (
      <span className="hif-guide__status" data-status="no_encontrado">
        <span aria-hidden="true">✗</span>{" "}
        {plural(row.noEncontrado, "no encontrada", "no encontradas")}
        {row.parcial > 0 && ` · ${plural(row.parcial, "parcial", "parciales")}`}
      </span>
    );
  }
  if (row.parcial > 0) {
    return (
      <span className="hif-guide__status" data-status="parcial">
        <span aria-hidden="true">◐</span> {plural(row.parcial, "parcial", "parciales")}
      </span>
    );
  }
  return (
    <span className="hif-guide__status" data-status="cubierto">
      <span aria-hidden="true">✓</span> Sin observaciones según precedentes
    </span>
  );
}

function TitularAnswer({
  row,
  dispositions,
}: {
  row: ChapterAgentRow;
  dispositions: Record<string, Disposition> | null;
}) {
  if (dispositions === null) return <span className="hif-guide__muted">Sin ingreso</span>;
  const declared = row.findings.flatMap((finding) => {
    const d = dispositions[finding.id];
    return d === undefined ? [] : [{ finding, d }];
  });
  if (declared.length === 0) {
    return <span className="hif-guide__muted">Sin respuesta declarada</span>;
  }
  return (
    <details className="hif-guide__declared">
      <summary>Declarado por el titular (no verificado) · {declared.length}</summary>
      <ul className="hif-guide__declared-list">
        {declared.map(({ finding, d }) => (
          <li key={finding.id}>
            <span className="hif-guide__declared-word">{DECLARED[d]}</span>
            <span className="hif-guide__muted">{finding.advice}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}

interface ReceivedFilingProps {
  fixture: PrecedentsFixture;
  submission: Submission | null;
}

export function ReceivedFiling({ fixture, submission }: ReceivedFilingProps) {
  const rows = chapterAgentRows(fixture);
  const dispositions = submission === null ? null : submission.dispositions;
  const columns: Column<ChapterAgentRow>[] = [
    {
      key: "chapter",
      header: "Capítulo",
      render: (row) => `Cap. ${String(row.chapter.number)} · ${row.chapter.title}`,
    },
    {
      key: "agent",
      header: "Evaluación del agente",
      render: (row) => <AgentStatus row={row} />,
    },
    {
      key: "titular",
      header: "Respuesta del titular",
      render: (row) => <TitularAnswer row={row} dispositions={dispositions} />,
    },
  ];

  return (
    <section className="hif-guide__received" aria-label="Ingreso recibido">
      {submission === null ? (
        <Notice tone="info" title="Aún no hay un ingreso enviado desde Nuevo ingreso." />
      ) : (
        <ReceivedCard submission={submission} />
      )}
      <Table
        caption="Evaluación del agente por capítulo"
        columns={columns}
        rows={rows}
        rowKey={(row) => row.chapter.id}
      />
    </section>
  );
}

function ReceivedCard({ submission }: { submission: Submission }) {
  const { project } = submission;
  const at = receivedAt(submission.submitted_at);
  const meta = [
    project.instrumento,
    project.tipologia === "" ? "" : `tipología ${project.tipologia}`,
    project.comuna,
    at === null ? "" : `recibido el ${at}`,
  ].filter((part) => part !== "");
  return (
    <Card
      title={`Ingreso recibido · ${project.nombre === "" ? "Proyecto sin nombre" : project.nombre}`}
      description={meta.join(" · ")}
      actions={
        <Badge tone="info" dot>
          Autorrevisión del titular adjunta
        </Badge>
      }
    />
  );
}
