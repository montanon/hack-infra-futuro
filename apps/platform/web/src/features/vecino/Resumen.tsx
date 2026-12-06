import { Button, Card, Heading, Stack, Text } from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Case, ParticipationWindow, Project } from "./data";
import {
  expedienteOf,
  MAP,
  participationNow,
  whatLines,
  whereLine,
  type ParticipationNow,
} from "./summary";
import { day, STAGE } from "./words";

/** A closed citizen participation, with the way to other projects on the map. */
export function ClosedParticipation({
  now,
}: {
  now: Extract<ParticipationNow, { kind: "closed" }>;
}) {
  return (
    <Stack gap={1}>
      <Text>
        {now.bySea
          ? "La participación cerró: el SEA la cerró antes de su plazo."
          : now.closesOn === null
            ? "La participación ciudadana está cerrada."
            : `La participación cerró el ${day(now.closesOn)}.`}
      </Text>
      <a href={MAP}>Buscar proyectos abiertos en el mapa</a>
    </Stack>
  );
}

function Source({ url }: { url: string | null | undefined }) {
  if (url === null || url === undefined) return null;
  return (
    <a href={url} target="_blank" rel="noreferrer">
      Ver fuente
    </a>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title}>
      <Stack gap={2}>
        <Heading level={2} size="lg">
          {title}
        </Heading>
        {children}
      </Stack>
    </section>
  );
}

interface ResumenProps {
  caseData: Case;
  project: Project | undefined;
  expedienteName: string | null;
  windows: readonly ParticipationWindow[];
  /** Opens the Participa tab. */
  onParticipate: () => void;
}

/** The project before the procedure: what it is, where it passes, where it stands, and taking part. */
export function Resumen({
  caseData,
  project,
  expedienteName,
  windows,
  onParticipate,
}: ResumenProps) {
  const expediente = expedienteOf(project, expedienteName);
  const what = whatLines(caseData, expediente);
  return (
    <Stack gap={6}>
      {what.length > 0 && (
        <Section title="¿Qué es?">
          {what.map((line) => (
            <Text key={line}>{line}</Text>
          ))}
          <Source url={expediente?.url} />
        </Section>
      )}
      {project !== undefined && <Where project={project} />}
      <Section title="¿En qué va?">
        <Text>{STAGE[caseData.state].label}</Text>
      </Section>
      <Section title="¿Puedo participar?">
        <CanITakePart
          real={caseData.mode === "replay"}
          now={participationNow(windows)}
          onParticipate={onParticipate}
        />
      </Section>
      <Commitments state={caseData.state} url={expediente?.url} />
    </Stack>
  );
}

function Where({ project }: { project: Project }) {
  const line = whereLine(project);
  if (line === "") return null;
  return (
    <Section title="¿Dónde pasa?">
      <Text>{line}</Text>
      {project.regions.length > 0 && (
        <Text tone="muted">{project.regions.map((r) => r.name).join(", ")}</Text>
      )}
      <Text>
        ¿Pasa cerca de mí? <a href={MAP}>Buscar en el mapa</a>
      </Text>
    </Section>
  );
}

function CanITakePart({
  real,
  now,
  onParticipate,
}: {
  real: boolean;
  now: ParticipationNow;
  onParticipate: () => void;
}) {
  if (real)
    return (
      <Text>
        Este es el expediente real: puedes leerlo completo, pero no recibe observaciones aquí.
      </Text>
    );
  switch (now.kind) {
    case "open":
      return (
        <Stack gap={2}>
          <Text>
            {now.closesOn === null
              ? "Sí, la participación ciudadana está abierta."
              : `Sí, hasta el ${day(now.closesOn)}, inclusive.`}
          </Text>
          <div>
            <Button variant="primary" onClick={onParticipate}>
              Escribir mi observación
            </Button>
          </div>
        </Stack>
      );
    case "upcoming":
      return <Text>{`Aún no: abre el ${day(now.opensOn)}.`}</Text>;
    case "closed":
      return <ClosedParticipation now={now} />;
    case "none":
      return <Text>Este proyecto no tiene participación ciudadana registrada.</Text>;
  }
}

/** What could change and what the company commits to: in the RCA, never an invented list. */
function Commitments({ state, url }: { state: Case["state"]; url: string | null | undefined }) {
  const phase = STAGE[state].phase;
  const decided = phase !== "antes" && phase !== "evaluacion";
  return (
    <Card title="¿Qué podría cambiar? ¿Qué compromete la empresa?">
      <Stack gap={1}>
        <Text>
          {decided
            ? "Está en la Resolución de Calificación Ambiental (RCA) del expediente."
            : "Lo fijará la Resolución de Calificación Ambiental (RCA) cuando el SEA califique el proyecto; mientras, está en el expediente."}
        </Text>
        <Source url={url} />
      </Stack>
    </Card>
  );
}
