// Recorded SEIA multi-pass evaluator benchmark (HIF-147 / HIF-265) surfaced in Guía de revisión.
// Replays a static snapshot from docs/research/hif-147-seia-evaluator-results.md; no live calls.
import { Badge, Card, Heading, Notice, Stat, Table, Text, type Column } from "@hif/web/ui";

import type { EvaluatorBenchmarkSnapshot, EvaluatorVariant } from "./evaluatorBenchmarkTypes";

import "./guide.css";

const EMPTY_VALUE = "—";

/** Formats an ISO calendar date ("YYYY-MM-DD") in Chilean Spanish without timezone drift. */
function formatDate(isoDate: string): string {
  const parsed = Date.parse(`${isoDate}T12:00:00Z`);
  if (Number.isNaN(parsed)) return isoDate;
  return new Date(parsed).toLocaleDateString("es-CL", {
    timeZone: "UTC",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

function formatRate(value: number | null): string {
  return value === null ? EMPTY_VALUE : value.toFixed(3).replace(".", ",");
}

function formatPercent(value: number | null): string {
  return value === null ? EMPTY_VALUE : `${(value * 100).toFixed(1).replace(".", ",")} %`;
}

function formatObservations(variant: EvaluatorVariant): string {
  if (variant.status === "failed") return "falló";
  if (variant.avg_observations === null) return EMPTY_VALUE;
  const raw = Number.isInteger(variant.avg_observations)
    ? String(variant.avg_observations)
    : variant.avg_observations.toFixed(1).replace(".", ",");
  return raw;
}

function formatSeconds(seconds: number): string {
  const whole = Math.round(seconds);
  const grouped = String(whole).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `${grouped} s`;
}

function formatCost(costUsd: number | null): string {
  return costUsd === null ? EMPTY_VALUE : `US$ ${costUsd.toFixed(2).replace(".", ",")}`;
}

function formatTimeAndCost(variant: EvaluatorVariant): string {
  const time = formatSeconds(variant.seconds_per_run);
  if (variant.cost_usd_per_run === null) return time;
  return `${time} · ${formatCost(variant.cost_usd_per_run)}`;
}

function bestSummary(best: EvaluatorVariant | null): string {
  if (best === null) return EMPTY_VALUE;
  const runsLabel = best.runs === 1 ? "1 corrida" : `${String(best.runs)} corridas`;
  return `${best.label} con ${best.model} (${runsLabel})`;
}

function VariantName({ variant }: { variant: EvaluatorVariant }) {
  return (
    <span className="hif-guide__benchmark-variant">
      <span>{variant.label}</span>
      {variant.recommended && (
        <Badge tone="success" dot>
          Mejor variante
        </Badge>
      )}
      {variant.status === "failed" && (
        <Badge tone="danger" dot>
          Falló
        </Badge>
      )}
    </span>
  );
}

const COLUMNS: Column<EvaluatorVariant>[] = [
  { key: "variant", header: "Variante", render: (row) => <VariantName variant={row} /> },
  { key: "model", header: "Modelo", render: (row) => row.model },
  { key: "runs", header: "Corridas", align: "end", render: (row) => String(row.runs) },
  { key: "obs", header: "Obs.", align: "end", render: (row) => formatObservations(row) },
  {
    key: "recall_detectable",
    header: "Recall detectable",
    align: "end",
    render: (row) => formatRate(row.recall_detectable),
  },
  {
    key: "recall_expert",
    header: "Recall juicio",
    align: "end",
    render: (row) => formatRate(row.recall_expert),
  },
  {
    key: "precision_formal",
    header: "Prec. formal",
    align: "end",
    render: (row) => formatRate(row.precision_formal),
  },
  {
    key: "precision_clarifications",
    header: "Prec. aclaraciones",
    align: "end",
    render: (row) => formatRate(row.precision_clarifications),
  },
  {
    key: "repetition",
    header: "Repetición",
    align: "end",
    render: (row) => formatRate(row.repetition),
  },
  {
    key: "runtime",
    header: "Tiempo / costo",
    align: "end",
    render: (row) => formatTimeAndCost(row),
  },
];

function BestVariantStats({
  best,
  detectableGold,
  expertGold,
}: {
  best: EvaluatorVariant;
  detectableGold: number;
  expertGold: number;
}) {
  const detectableHint = [
    formatPercent(best.recall_detectable),
    `${String(detectableGold)} filas detectables`,
  ].join(" · ");
  const expertHint = `${formatPercent(best.recall_expert)} · ${String(expertGold)} filas`;
  const formalHint = [
    formatPercent(best.precision_formal),
    "dato faltante, error, inconsistencia",
  ].join(" · ");
  const clarificationHint = [
    formatPercent(best.precision_clarifications),
    "aclaración o estudio",
  ].join(" · ");
  const repetitionHint = [
    formatPercent(best.repetition),
    `${formatObservations(best)} obs.`,
    formatTimeAndCost(best),
  ].join(" · ");

  return (
    <div className="hif-guide__benchmark-stats">
      <Stat
        label="Recall detectable"
        value={formatRate(best.recall_detectable)}
        hint={detectableHint}
      />
      <Stat
        label="Recall juicio experto"
        value={formatRate(best.recall_expert)}
        hint={expertHint}
      />
      <Stat label="Precisión formal" value={formatRate(best.precision_formal)} hint={formalHint} />
      <Stat
        label="Precisión aclaraciones"
        value={formatRate(best.precision_clarifications)}
        hint={clarificationHint}
      />
      <Stat
        label="Repetición"
        value={formatRate(best.repetition)}
        hint={repetitionHint}
        tone="success"
      />
    </div>
  );
}

interface EvaluatorBenchmarkProps {
  benchmark: EvaluatorBenchmarkSnapshot | null;
}

export function EvaluatorBenchmark({ benchmark }: EvaluatorBenchmarkProps) {
  if (benchmark === null || benchmark.variants.length === 0) {
    return (
      <section className="hif-guide__benchmark" aria-labelledby="hif-guide-benchmark-title">
        <Heading level={2} size="lg" id="hif-guide-benchmark-title">
          Evaluador multipaso SEIA · corrida grabada
        </Heading>
        <Notice tone="info" title="Sin corrida grabada del evaluador multipaso.">
          Ejecuta el benchmark por línea de comandos para generar resultados medidos.
        </Notice>
      </section>
    );
  }

  const best = benchmark.variants.find((v) => v.id === benchmark.best_variant_id) ?? null;
  const dateLabel = formatDate(benchmark.recorded_at);
  const { case: target } = benchmark;

  return (
    <section className="hif-guide__benchmark" aria-labelledby="hif-guide-benchmark-title">
      <header className="hif-guide__benchmark-header">
        <Heading level={2} size="lg" id="hif-guide-benchmark-title">
          Evaluador multipaso SEIA · corrida grabada
        </Heading>
        <Badge tone="info" dot>
          Benchmark CLI · ronda {String(target.round)}
        </Badge>
      </header>

      <Text tone="muted" prose>
        Corrida offline ejecutada el {dateLabel} sobre {target.name} ({target.instrument}{" "}
        {target.expediente}, entrada congelada sha256 {target.input_sha256}). Mejor configuración
        medida: {bestSummary(best)}.
      </Text>

      {best !== null && (
        <BestVariantStats
          best={best}
          detectableGold={target.detectable_gold}
          expertGold={target.expert_gold}
        />
      )}

      <Table
        caption={`Variantes medidas en ${target.name} (ronda ${String(target.round)}, ${dateLabel})`}
        columns={COLUMNS}
        rows={benchmark.variants}
        rowKey={(row) => row.id}
      />

      {benchmark.takeaways.length > 0 && (
        <Card title="Qué mostró el benchmark">
          <ul className="hif-guide__list">
            {benchmark.takeaways.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Card>
      )}

      <Notice tone="info" title={benchmark.caveat_title}>
        <p>{benchmark.caveat_body}</p>
      </Notice>

      <footer className="hif-guide__provenance">
        <Text tone="muted" size="sm">
          Fuente: {benchmark.source_doc} · CLI: {benchmark.cli_module}
        </Text>
      </footer>
    </section>
  );
}
