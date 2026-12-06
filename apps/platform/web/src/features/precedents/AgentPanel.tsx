// The agent's side panel of the blind test (HIF-246): who it is, what it was given, how it
// narrowed the precedents, a work log that grows with the playback, and the verdict. Every number
// comes from the fixture; nothing here is invented or hard-coded.
import { Badge, Button, Heading, Notice, Stat, Text } from "@hif/web/ui";

import type { CoverageStatus, PrecedentsFixture } from "./types";
import type { Playback } from "./usePlayback";
import { verdictText } from "./verdict";
import "./agent-panel.css";

interface AgentPanelProps {
  fixture: PrecedentsFixture;
  playback: Playback;
}

const FOOTER =
  "Revisión automática y voluntaria. No es un acto del SEA ni reemplaza la admisibilidad ni la evaluación.";
const MATCHING_NOTE =
  "Coincidencias juzgadas por un modelo; los pares mostrados, verificados a mano.";

/** "1 cubierta" / "3 cubiertas": counts in words, never colour alone. */
function count(n: number, one: string, many: string): string {
  return `${String(n)} ${n === 1 ? one : many}`;
}

/** The run's date and time as Chile reads them, in the run's own time zone. */
function formatRun(recordedAt: string): { fecha: string; hora: string } {
  const date = new Date(recordedAt);
  const zone = { timeZone: "America/Santiago" } as const;
  return {
    fecha: date.toLocaleDateString("es-CL", {
      ...zone,
      day: "numeric",
      month: "long",
      year: "numeric",
    }),
    hora: date.toLocaleTimeString("es-CL", { ...zone, hour: "2-digit", minute: "2-digit" }),
  };
}

export function RunChip({ fixture }: { fixture: PrecedentsFixture }) {
  if (fixture.run.model === "STUB") {
    return (
      <p className="hif-agent-panel__chip" data-stub="true">
        Datos de ejemplo
      </p>
    );
  }
  // No model run recorded yet: say so instead of formatting an empty date.
  if (fixture.run.recorded_at === "" || Number.isNaN(Date.parse(fixture.run.recorded_at))) {
    return (
      <p className="hif-agent-panel__chip" data-stub="true">
        Aún no hay una corrida del modelo registrada para esta prueba.
      </p>
    );
  }
  const { fecha, hora } = formatRun(fixture.run.recorded_at);
  return (
    <p className="hif-agent-panel__chip">
      Experimento ejecutado el {fecha} a las {hora} con {fixture.run.model} sobre la DIA original de
      ST5. Esta pantalla reproduce ese resultado.
    </p>
  );
}

/** The log lines the agent has "written" so far, each a template over the fixture's numbers. */
function logLines(fixture: PrecedentsFixture, playback: Playback): string[] {
  const { subject, funnel, precedents, chapters, findings } = fixture;
  const lines = [`Recibí la ${subject.instrument} original de ${subject.name}.`];
  funnel.slice(0, playback.funnelShown).forEach((step, i) => {
    lines.push(`${i === 0 ? "Encontré" : "Quedan"} ${String(step.count)} ${step.label}.`);
  });
  if (playback.funnelShown < funnel.length) return lines;

  const used = precedents.filter((p) => p.used);
  if (used.length > 0) {
    const names = used.map((p) => p.name).join(", ");
    lines.push(`Comparo contra lo que el SEA le pidió a ${names}.`);
  }
  const ordered = [...chapters].sort((a, b) => a.number - b.number);
  for (const chapter of ordered) {
    if (!playback.readThemes.has(chapter.id)) continue;
    const of = (status: CoverageStatus) =>
      findings.filter((f) => f.theme === chapter.id && f.status === status).length;
    const total = findings.filter((f) => f.theme === chapter.id).length;
    const tally =
      total === 0
        ? "sin temas en el precedente"
        : [
            count(of("cubierto"), "cubierta", "cubiertas"),
            count(of("parcial"), "parcial", "parciales"),
            count(of("no_encontrado"), "no encontrada", "no encontradas"),
          ].join(", ");
    lines.push(`Cap. ${String(chapter.number)} · ${chapter.title}: ${tally}`);
  }
  if (playback.phase === "reveal" || playback.done) {
    lines.push(
      `Abrimos el ICSARA real de ${subject.name}: ${String(subject.icsara1_total)} observaciones.`
    );
  }
  return lines;
}

function StatusBadge({ playback }: { playback: Playback }) {
  if (playback.done) {
    return (
      <Badge tone="success" dot>
        Lectura terminada
      </Badge>
    );
  }
  const label =
    playback.phase === "intro"
      ? "Preparando…"
      : playback.phase === "funnel"
        ? "Buscando precedentes…"
        : playback.phase === "reading"
          ? "Leyendo…"
          : "Comparando…";
  return (
    <Badge tone="brand" dot="pulse">
      {label}
    </Badge>
  );
}

function Stats({ fixture }: { fixture: PrecedentsFixture }) {
  const { measured, subject } = fixture;
  const showMatched = measured.matched !== null;
  const showImpact = subject.icsara_rounds !== null && subject.days_to_rca !== null;
  if (!showMatched && !showImpact) return null;
  return (
    <div className="hif-agent-panel__stats">
      {measured.matched !== null && (
        <div className="hif-agent-panel__hero">
          <Stat
            label="coinciden con advertencias del agente"
            value={`${String(measured.matched)} de ${String(measured.total)}`}
            hint={
              measured.matched_detectable !== null
                ? `${String(measured.matched_detectable)} de las ${String(measured.detectable_total)} detectables antes del ingreso`
                : undefined
            }
          />
          <p className="hif-agent-panel__note">{MATCHING_NOTE}</p>
        </div>
      )}
      {subject.icsara_rounds !== null && subject.days_to_rca !== null && (
        <div className="hif-agent-panel__impact">
          <Stat
            label={subject.name}
            value={`${count(subject.icsara_rounds, "ronda", "rondas")} de ICSARA · ${count(subject.days_to_rca, "día", "días")} hasta la RCA`}
          />
        </div>
      )}
    </div>
  );
}

function Funnel({ fixture, playback }: AgentPanelProps) {
  const { funnel, precedents } = fixture;
  if (playback.funnelShown === 0) return null;
  const complete = playback.funnelShown >= funnel.length;
  return (
    <section className="hif-agent-panel__section" aria-label="Precedentes">
      <Heading level={3}>Precedentes</Heading>
      <ol className="hif-agent-panel__funnel">
        {funnel.slice(0, playback.funnelShown).map((step) => (
          <li key={step.label} className="hif-agent-panel__rise">
            <span className="hif-agent-panel__count">{step.count}</span> {step.label}
          </li>
        ))}
      </ol>
      {complete && precedents.length > 0 && (
        <ul className="hif-agent-panel__precedents">
          {precedents.map((p) => (
            <li key={p.expediente} className="hif-agent-panel__precedent hif-agent-panel__rise">
              <p className="hif-agent-panel__precedent-name">{p.name}</p>
              <p className="hif-agent-panel__meta">
                {p.comuna} · {p.filed_on.slice(0, 4)} · {p.outcome}
              </p>
              {p.used ? (
                <Badge tone="brand" dot>
                  {p.icsara}: usado
                </Badge>
              ) : (
                <Badge tone="neutral">{p.icsara}: no usado</Badge>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function AgentPanel({ fixture, playback }: AgentPanelProps) {
  const { subject } = fixture;
  const usedCount = fixture.precedents.filter((p) => p.used).length;
  const lines = logLines(fixture, playback);
  const funnelDone = playback.funnelShown >= fixture.funnel.length && playback.phase !== "intro";
  return (
    <aside className="hif-agent-panel" aria-label="Agente de precedentes">
      <header className="hif-agent-panel__header">
        <Heading level={2} size="lg">
          Prueba ciega · {subject.name} ({subject.comuna}, {subject.instrument})
        </Heading>
        <StatusBadge playback={playback} />
      </header>
      <RunChip fixture={fixture} />

      <div className="hif-agent-panel__intro">
        <Text>El SEA le devolvió {subject.icsara1_total} observaciones en su primer ICSARA.</Text>
        <Text tone="muted">
          Se las escondimos al agente. Le dimos solo la DIA original y lo que el SEA pidió antes a
          un proyecto comparable.
        </Text>
      </div>
      <Stats fixture={fixture} />

      <Funnel fixture={fixture} playback={playback} />
      {funnelDone && (
        <Notice
          tone="info"
          title={`Basado en ${count(usedCount, "expediente comparable", "expedientes comparables")} con primer ICSARA (RM).`}
        />
      )}

      <section className="hif-agent-panel__section" aria-label="Bitácora del agente">
        <Heading level={3}>Bitácora</Heading>
        <ol className="hif-agent-panel__log" aria-live="polite">
          {lines.map((line, i) => (
            <li key={`${String(i)}:${line}`} className="hif-agent-panel__rise">
              {line}
            </li>
          ))}
        </ol>
      </section>

      {playback.done && (
        <p className="hif-agent-panel__verdict hif-agent-panel__rise">{verdictText(fixture)}</p>
      )}

      <div className="hif-agent-panel__controls">
        {!playback.done && (
          <Button variant="ghost" size="sm" onClick={playback.skip}>
            Saltar al resultado
          </Button>
        )}
        <Button variant="secondary" size="sm" onClick={playback.restart}>
          Repetir
        </Button>
      </div>
      <p className="hif-agent-panel__footer">{FOOTER}</p>
    </aside>
  );
}
