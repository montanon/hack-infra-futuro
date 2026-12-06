import { Button, Card, Heading, Stack, Text } from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Case, ParticipationWindow, Project } from "./data";
import {
  expedienteOf,
  INSTRUMENT,
  instrumentOf,
  investmentText,
  MAP,
  participationNow,
  whereLine,
  type Expediente,
  type ParticipationNow,
} from "./summary";
import { day, STAGE } from "./words";

/**
 * The expediente e-SEIA lists (it has a seia_id), which carries the project's facts: a simulation's
 * own expediente on the platform has none, so the listed one speaks for the project.
 */
function listedOf(project: Project | undefined, name: string | null): Expediente | null {
  const listed = project?.expedientes.filter((e) => e.seia_id !== null) ?? [];
  return listed.find((e) => e.name === name) ?? listed[0] ?? expedienteOf(project, name);
}

/** "b.1) Líneas de transmisión eléctrica" → "Líneas de transmisión eléctrica". */
function typologyOf(name: string | null): string | null {
  const plain = (name ?? "").replace(/^\s*[a-zñ](?:\.\d+)*\)\s*/i, "").trim();
  return plain === "" ? null : plain;
}

/**
 * What the project is, in one sentence from the facts the listing has: "Líneas de transmisión
 * eléctrica de alto voltaje, de Transelec S.A. Inversión US$ 1.480 millones." Null when it has none.
 */
function whatItIs(listed: Expediente | null): string | null {
  const typology = typologyOf(listed?.typology_name ?? null);
  const titular = listed?.titular_name ?? null;
  const investment = investmentText(listed?.investment_usd ?? null);
  const parts = [whoIs(typology, titular), investment === null ? null : `Inversión ${investment}`];
  const sentences = parts.filter((part) => part !== null).map(sentence);
  return sentences.length === 0 ? null : sentences.join(" ");
}

/** "Líneas de transmisión, de Transelec S.A.", or the part it has: "Proyecto de Transelec S.A.". */
function whoIs(typology: string | null, titular: string | null): string | null {
  if (titular === null) return typology;
  return typology === null ? `Proyecto de ${titular}` : `${typology}, de ${titular}`;
}

/** Ends a sentence with a period, unless it already has one ("S.A."). */
const sentence = (text: string) => (text.endsWith(".") ? text : `${text}.`);

const PARTICLES = new Set(["de", "del", "la", "las", "los", "y"]);

/** "METROPOLITANA DE SANTIAGO" as the API names it → "Metropolitana de Santiago"; accents kept. */
function placeName(name: string): string {
  return name
    .trim()
    .toLocaleLowerCase("es-CL")
    .split(/\s+/)
    .map((word, i) =>
      i > 0 && PARTICLES.has(word)
        ? word
        : word.replace(/(^|[-'’])(\p{L})/gu, (_, sep: string, c: string) => sep + c.toUpperCase())
    )
    .join(" ");
}

const placeNames = (places: readonly { name: string }[]) =>
  places.map((p) => placeName(p.name)).join(", ");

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
  const listed = listedOf(project, expedienteName);
  const sentence = whatItIs(listed);
  const instrument =
    instrumentOf(caseData, expedienteOf(project, expedienteName)) ?? instrumentOf(caseData, listed);
  const what = [sentence, instrument === undefined ? null : INSTRUMENT[instrument]].filter(
    (line) => line !== null
  );
  return (
    <Stack gap={6}>
      {what.length > 0 && (
        <Section title="¿Qué es?">
          {what.map((line) => (
            <Text key={line}>{line}</Text>
          ))}
          <Source url={listed?.url} />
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
      <Commitments state={caseData.state} url={listed?.url} />
    </Stack>
  );
}

function Where({ project }: { project: Project }) {
  const line = whereLine(project);
  if (line === "") return null;
  return (
    <Section title="¿Dónde pasa?">
      <Text>{line}</Text>
      {project.regions.length > 0 && <Text tone="muted">{placeNames(project.regions)}</Text>}
      {project.comunas.length > 0 && (
        <details>
          <summary>
            {project.comunas.length === 1
              ? "Ver la comuna"
              : `Ver las ${String(project.comunas.length)} comunas`}
          </summary>
          <Text>{placeNames(project.comunas)}</Text>
        </details>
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
