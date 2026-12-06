// "Prueba ciega" (HIF-246): the titular's self-review before filing, replayed from one committed
// model run. One playback cursor drives the agent panel, the outline of the filing, the reveal and
// the map inset; the titular disposes of each note and then marks the DIA as ready.
import { Button, Notice } from "@hif/web/ui";
import { useEffect, useRef, useState, type RefObject } from "react";

import { AgentPanel } from "./AgentPanel";
import { readyToFile, useDispositions } from "./dispositions";
import fixtureJson from "./fixture.json";
import { FilingOutline } from "./FilingOutline";
import { PrecedentMapInset } from "./PrecedentMapInset";
import { RevealPairs } from "./RevealPairs";
import type { PrecedentsFixture } from "./types";
import { usePlayback, type Phase } from "./usePlayback";
import { verdictText } from "./verdict";

import "./screen.css";

const FIXTURE = fixtureJson as PrecedentsFixture;

const stillMotion = () =>
  typeof window.matchMedia === "function" &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Brings the act that just began into view: the reveal pairs, then the verdict's controls. A
 *  screen that opens on the verdict (reduced motion) stays where it is. */
function useActScroll(
  phase: Phase,
  reveal: RefObject<HTMLElement | null>,
  verdict: RefObject<HTMLElement | null>
) {
  const previous = useRef(phase);
  useEffect(() => {
    if (previous.current === phase) return;
    previous.current = phase;
    const target =
      phase === "reveal" ? reveal.current : phase === "verdict" ? verdict.current : null;
    if (typeof target?.scrollIntoView !== "function") return;
    target.scrollIntoView({ block: "start", behavior: stillMotion() ? "auto" : "smooth" });
  }, [phase, reveal, verdict]);
}

interface ReviewScreenProps {
  /** The run to replay; the committed fixture by default (tests pass their own). */
  fixture?: PrecedentsFixture;
  /** Leave the map inset out (tests, or a screen with no WebGL to spare). */
  map?: boolean;
}

export function ReviewScreen({ fixture = FIXTURE, map = true }: ReviewScreenProps) {
  const playback = usePlayback(fixture);
  const { dispositions, dispose } = useDispositions();
  const [marked, setMarked] = useState(false);
  const ready = readyToFile(fixture, dispositions);
  const { phase } = playback;
  const revealing = phase === "reveal" || phase === "verdict";
  const revealRef = useRef<HTMLDivElement>(null);
  const verdictRef = useRef<HTMLDivElement>(null);
  useActScroll(phase, revealRef, verdictRef);

  return (
    <div className="hif-precedents" data-phase={phase}>
      <div className="hif-precedents__layout">
        {map && (
          <div className="hif-precedents__map">
            <PrecedentMapInset fixture={fixture} playback={playback} />
          </div>
        )}
        <section className="hif-precedents__main" aria-label="Tu DIA, capítulo por capítulo">
          {revealing && (
            <div className="hif-precedents__reveal" ref={revealRef}>
              <RevealPairs fixture={fixture} shown={playback.revealShown} />
            </div>
          )}
          {playback.done && (
            <div className="hif-precedents__file" ref={verdictRef}>
              <p className="hif-precedents__verdict">{verdictText(fixture)}</p>
              {marked ? (
                <Notice tone="success" title="Lista para presentar.">
                  Tu autorrevisión viajará adjunta.
                </Notice>
              ) : (
                <Button
                  variant="primary"
                  size="lg"
                  disabled={!ready}
                  onClick={() => {
                    setMarked(true);
                  }}
                >
                  Marcar como lista para presentar
                </Button>
              )}
              {!ready && !marked && (
                <p className="hif-precedents__hint">
                  Marca cada tema no encontrado como «Revisado» o «Descartar» para continuar.
                </p>
              )}
            </div>
          )}
          <FilingOutline
            fixture={fixture}
            playback={playback}
            mode="titular"
            dispositions={dispositions}
            onDispose={dispose}
          />
        </section>
        <div className="hif-precedents__panel">
          <AgentPanel fixture={fixture} playback={playback} />
        </div>
      </div>
    </div>
  );
}
