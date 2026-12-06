// "Información adicional del agente" (HIF-246): what the agent adds for the evaluador beyond the
// titular's filing. Where to start, where to look in the DIA, which precedents fed the run and
// what the real case went through. Every number comes from the fixture; nothing is a prediction.
import { Card, Heading, Text } from "@hif/web/ui";

import { RunChip } from "./AgentPanel";
import { chapterAgentRows, openItems, plural, type ChapterAgentRow } from "./guideRows";
import type { PrecedentsFixture } from "./types";

import "./guide.css";

const FIRST_COUNT = 3;

const chapterName = (row: ChapterAgentRow) =>
  `Cap. ${String(row.chapter.number)} · ${row.chapter.title}`;

/** One line on why a chapter comes first: its open items and whose ICSARA they come from. */
function reason(row: ChapterAgentRow): string {
  const parts: string[] = [];
  if (row.noEncontrado > 0) {
    parts.push(plural(row.noEncontrado, "tema no encontrado", "temas no encontrados"));
  }
  if (row.parcial > 0) parts.push(plural(row.parcial, "tratado a medias", "tratados a medias"));
  const projects = [...new Set(row.findings.map((f) => f.precedent.project))];
  return `${parts.join(" y ")} en la DIA, de lo que el SEA pidió a ${projects.join(", ")}.`;
}

/** The DIA sections the agent cited for a chapter, each once, in reading order of first use. */
function wheres(row: ChapterAgentRow): { places: string[]; unplaced: number } {
  const places = [...new Set(row.findings.flatMap((f) => (f.where === null ? [] : [f.where])))];
  return { places, unplaced: row.findings.filter((f) => f.where === null).length };
}

export function AgentBrief({ fixture }: { fixture: PrecedentsFixture }) {
  const rows = chapterAgentRows(fixture);
  const first = rows.filter((row) => openItems(row) > 0).slice(0, FIRST_COUNT);
  const located = rows.filter((row) => row.findings.length > 0);
  const used = fixture.precedents.filter((p) => p.used).length;
  const { subject } = fixture;
  const realCase = subject.icsara_rounds !== null && subject.days_to_rca !== null;

  return (
    <section className="hif-guide__brief" aria-labelledby="hif-guide-brief-title">
      <Heading level={2} size="lg" id="hif-guide-brief-title">
        Información adicional del agente
      </Heading>

      <div className="hif-guide__brief-grid">
        <Card title="Qué revisar primero">
          {first.length === 0 ? (
            <Text tone="muted" size="sm">
              Ningún capítulo quedó con temas abiertos según los precedentes.
            </Text>
          ) : (
            <ol className="hif-guide__list">
              {first.map((row) => (
                <li key={row.chapter.id}>
                  <span className="hif-guide__item-title">{chapterName(row)}</span>
                  <span className="hif-guide__muted">{reason(row)}</span>
                </li>
              ))}
            </ol>
          )}
        </Card>

        <Card title="Dónde mirar en la DIA">
          <ul className="hif-guide__list">
            {located.map((row) => {
              const { places, unplaced } = wheres(row);
              return (
                <li key={row.chapter.id}>
                  <span className="hif-guide__item-title">{chapterName(row)}</span>
                  {places.length > 0 && <span>{places.join(" · ")}</span>}
                  {unplaced > 0 && (
                    <span className="hif-guide__muted">
                      {plural(unplaced, "tema sin ubicación", "temas sin ubicación")} en la DIA
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </Card>

        <Card title="Precedentes usados">
          <ul className="hif-guide__list">
            {fixture.precedents.map((p) => (
              <li key={p.expediente} data-used={p.used}>
                <span className="hif-guide__item-title">{p.name}</span>
                <span className="hif-guide__muted">
                  {p.comuna} · {p.filed_on.slice(0, 4)} · {p.outcome}
                </span>
                <span className="hif-guide__use" data-used={p.used}>
                  {p.used
                    ? `Usado: ${plural(p.n_obs, "observación", "observaciones")} de su ${p.icsara}`
                    : `No usado: ${p.icsara}`}
                </span>
              </li>
            ))}
          </ul>
        </Card>

        {realCase && (
          <Card
            title="Qué esperar"
            description="Lo que pasó en el caso real; no es una predicción."
          >
            <Text>
              En ST5 real: {subject.icsara_rounds} rondas de ICSARA y {subject.days_to_rca} días
              hasta la RCA.
            </Text>
          </Card>
        )}
      </div>

      <footer className="hif-guide__provenance">
        <RunChip fixture={fixture} />
        <Text tone="muted" size="sm">
          Basado en {used} {used === 1 ? "expediente comparable" : "expedientes comparables"} con
          primer ICSARA (RM).
        </Text>
        <Text tone="muted" size="sm">
          Material de apoyo. No sustituye el criterio del evaluador ni los pronunciamientos de los
          organismos.
        </Text>
      </footer>
    </section>
  );
}
