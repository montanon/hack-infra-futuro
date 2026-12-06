// "Guía de revisión" (HIF-246): the evaluador's dossier on the filing the titular sent from
// "Nuevo ingreso". The agent evaluates it on its own (ReceivedFiling), adds what the evaluador
// should know (AgentBrief), then lays out the same read-only outline, ordered by precedent
// frequency, never by what the titular declared.
import { useEffect, useState } from "react";

import { Heading, Spinner, Stack, Text } from "@hif/web/ui";

import { AgentBrief } from "./AgentBrief";
import { EvaluadorAgentReview } from "./EvaluadorAgentReview";
import { useDispositions } from "./dispositions";
import benchmarkJson from "./evaluatorBenchmark.json";
import { EvaluatorBenchmark } from "./EvaluatorBenchmark";
import type { EvaluatorBenchmarkSnapshot } from "./evaluatorBenchmarkTypes";
import fixtureJson from "./fixture.json";
import { FilingOutline } from "./FilingOutline";
import { ReceivedFiling } from "./ReceivedFiling";
import { useSubmission } from "./submission";
import type { PrecedentsFixture } from "./types";

import "./guide.css";
import "./screen.css";

const FIXTURE = fixtureJson as PrecedentsFixture;
const BENCHMARK = benchmarkJson as EvaluatorBenchmarkSnapshot;

/** How long the agent "prepares" the guide; reduced motion skips it. */
const PREPARE_MS = 1200;

const prefersStill = () =>
  typeof window.matchMedia === "function" &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** True once the short preparation beat is over (at once with reduced motion or no delay). */
function usePrepared(prepareMs: number): boolean {
  const [ready, setReady] = useState(() => prepareMs <= 0 || prefersStill());
  useEffect(() => {
    if (ready) return;
    const timer = window.setTimeout(() => {
      setReady(true);
    }, prepareMs);
    return () => {
      window.clearTimeout(timer);
    };
  }, [ready, prepareMs]);
  return ready;
}

interface EvaluadorGuideProps {
  fixture?: PrecedentsFixture;
  /** Recorded SEIA evaluator CLI benchmark snapshot (HIF-147 / HIF-265). */
  benchmark?: EvaluatorBenchmarkSnapshot | null;
  /** The preparation beat in ms (tests pass 0). */
  prepareMs?: number;
}

export function EvaluadorGuide({
  fixture = FIXTURE,
  benchmark = BENCHMARK,
  prepareMs = PREPARE_MS,
}: EvaluadorGuideProps) {
  const { submission } = useSubmission();
  const live = useDispositions();
  const ready = usePrepared(prepareMs);
  // The filed answers when there is a filing; otherwise the titular's live ones from the replay.
  const dispositions = submission === null ? live.dispositions : submission.dispositions;
  const { subject } = fixture;

  return (
    <div className="hif-precedents hif-precedents--guide hif-guide" aria-busy={!ready || undefined}>
      <Stack gap={6}>
        <Stack gap={3}>
          <Heading level={1} size="xl">
            Guía de revisión · {subject.name}
          </Heading>
          <Text size="lg" prose>
            Un agente evaluó el ingreso contra lo que el SEA pidió a expedientes comparables y te
            dejó un expediente de apoyo: qué revisar primero, dónde mirar en la {subject.instrument}{" "}
            y qué declaró el titular.
          </Text>
        </Stack>

        {ready ? (
          <div className="hif-guide__sections">
            <ReceivedFiling fixture={fixture} submission={submission} />
            {submission !== null && (
              <EvaluadorAgentReview fixture={fixture} submission={submission} />
            )}
            <AgentBrief fixture={fixture} />
            <EvaluatorBenchmark benchmark={benchmark} />
            <FilingOutline fixture={fixture} mode="evaluador" dispositions={dispositions} />
          </div>
        ) : (
          <div className="hif-guide__preparing" role="status">
            <Spinner />
            <span>Preparando tu guía…</span>
          </div>
        )}
      </Stack>
    </div>
  );
}
