import { Card, Heading, Stack, Text } from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Project } from "@/api/client";

import { fichaOf, instrumentName, seiaExpediente, type Ficha } from "./ficha";
import type { HistoryRow } from "./seiaStages";

export interface ProjectFactsProps {
  project: Project;
  /** The case's history: its filing step names the instrument. */
  history: readonly HistoryRow[];
  /** The case's own expediente; the project's listed one speaks when it has no listing data. */
  expedienteName: string | null;
  /** The sections' heading level: 3 in a tab, 4 inside the rail's card. */
  level?: 3 | 4;
  /** Adds "¿Qué podría cambiar? ¿Qué compromete la empresa?", pointing to the RCA. */
  rca?: boolean;
}

/** "Ver fuente" to the expediente in e-SEIA; nothing when the listing has no address. */
export function SourceLink({ url, label = "Ver fuente" }: { url: string | null; label?: string }) {
  if (url === null) return null;
  return (
    <a href={url} target="_blank" rel="noreferrer">
      {label}
    </a>
  );
}

function Section({ level, title, children }: { level: 3 | 4; title: string; children: ReactNode }) {
  return (
    <section>
      <Stack gap={1}>
        <Heading level={level} size="md">
          {title}
        </Heading>
        {children}
      </Stack>
    </section>
  );
}

function WhatItIs({ ficha, level }: { ficha: Ficha; level: 3 | 4 }) {
  const lines = [
    ficha.typology,
    ficha.instrument === null ? null : `Instrumento: ${instrumentName(ficha.instrument)}`,
    ficha.titular === null ? null : `Titular: ${ficha.titular}`,
    ficha.investment === null ? null : `Inversión: ${ficha.investment}`,
  ].filter((line) => line !== null);
  if (lines.length === 0) return null;
  return (
    <Section level={level} title="¿Qué es?">
      {lines.map((line) => (
        <Text key={line} size="sm">
          {line}
        </Text>
      ))}
    </Section>
  );
}

function WhereItPasses({
  project,
  place,
  level,
}: {
  project: Project;
  place: string | null;
  level: 3 | 4;
}) {
  const comunas = project.comunas.length;
  return (
    <Section level={level} title="¿Dónde pasa?">
      {place !== null && <Text size="sm">{place}</Text>}
      {project.regions.length > 0 && (
        <Text size="sm">{project.regions.map((r) => r.name).join(", ")}</Text>
      )}
      {comunas > 0 && (
        <details>
          <summary>
            {comunas === 1 ? "Ver la comuna" : `Ver las ${String(comunas)} comunas`}
          </summary>
          <Text size="sm">{project.comunas.map((c) => c.name).join(", ")}</Text>
        </details>
      )}
      <Text size="sm">
        ¿Pasa cerca de mí? <a href="?screen=mapa">Buscar en el mapa</a>
      </Text>
    </Section>
  );
}

/**
 * What the project is and where it passes, in plain words, each fact from the listing and with its
 * source; a fact the listing lacks is left out. The vecino's Resumen puts it in a tab (with `rca`),
 * the frame's rail in its "El proyecto" card.
 */
export function ProjectFacts({
  project,
  history,
  expedienteName,
  level = 3,
  rca = false,
}: ProjectFactsProps) {
  const ficha = fichaOf(project, history, expedienteName);
  return (
    <Stack gap={4}>
      <WhatItIs ficha={ficha} level={level} />
      <WhereItPasses project={project} place={ficha.place} level={level} />
      {rca && ficha.url !== null && (
        <Card title="¿Qué podría cambiar? ¿Qué compromete la empresa?">
          <Text size="sm">
            Está en la Resolución de Calificación Ambiental (RCA) del expediente.{" "}
            <SourceLink url={ficha.url} />
          </Text>
        </Card>
      )}
    </Stack>
  );
}

interface ProjectRailProps extends Omit<ProjectFactsProps, "level" | "rca"> {
  /** How many documents the case has on the platform; leave out while unknown. */
  documents?: number | undefined;
}

/** The rail's "El proyecto" card: the facts, the documents on the platform and the source. */
export function ProjectRail({ documents, ...facts }: ProjectRailProps) {
  const url = seiaExpediente(facts.project, facts.expedienteName)?.url ?? null;
  return (
    <Card title="El proyecto">
      <Stack gap={3}>
        <ProjectFacts {...facts} level={4} />
        {documents !== undefined && (
          <Text size="sm">
            {documents === 1 ? "1 documento" : `${String(documents)} documentos`}
          </Text>
        )}
        <SourceLink url={url} />
      </Stack>
    </Card>
  );
}
