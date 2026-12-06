import { Badge, Card, Stack, Text } from "@hif/web/ui";

import type { Project } from "@/api/client";

import { projectFacts } from "./caseFacts";
import type { HistoryRow } from "./seiaStages";

interface ProjectCardProps {
  project: Project;
  /** The case's history: its filing step names the instrument. */
  history: readonly HistoryRow[];
  /** The case's own expediente, to pick its titular among the project's. */
  expedienteName: string | null;
  /** How many documents the case has on the platform; leave out while unknown. */
  documents?: number | undefined;
}

function Line({ term, children }: { term: string; children: string }) {
  return (
    <div>
      <dt>
        <Text size="sm" tone="muted">
          {term}
        </Text>
      </dt>
      <dd>
        <Text size="sm">{children}</Text>
      </dd>
    </div>
  );
}

/** The rail's card of the project the case belongs to. */
export function ProjectCard({ project, history, expedienteName, documents }: ProjectCardProps) {
  const facts = projectFacts(project, history, expedienteName);
  return (
    <Card
      title={project.name}
      actions={
        facts.instrument === null ? undefined : <Badge tone="brand">{facts.instrument}</Badge>
      }
    >
      <Stack gap={3}>
        <dl>
          {facts.titular !== null && <Line term="Titular">{facts.titular}</Line>}
          {facts.comunas !== "" && <Line term="Comunas">{facts.comunas}</Line>}
          {facts.regions !== "" && <Line term="Región">{facts.regions}</Line>}
        </dl>
        {documents !== undefined && documents > 0 && (
          <Text size="sm">
            {documents === 1 ? "1 documento" : `${String(documents)} documentos`}
          </Text>
        )}
        <a href="?screen=mapa">Ver en el mapa</a>
      </Stack>
    </Card>
  );
}
