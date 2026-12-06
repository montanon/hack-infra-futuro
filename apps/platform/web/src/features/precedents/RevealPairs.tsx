// The reveal: what the agent warned before filing, beside what the SEA actually observed in
// ST5's first ICSARA months later. Only the hand-checked pairs in the fixture are shown.
import type { PrecedentsFixture } from "./types";

import "./reveal.css";

interface RevealPairsProps {
  fixture: PrecedentsFixture;
  /** How many pairs are visible (playback.revealShown). */
  shown: number;
}

export function RevealPairs({ fixture, shown }: RevealPairsProps) {
  const findings = new Map(fixture.findings.map((finding) => [finding.id, finding]));
  const pairs = fixture.reveal.slice(0, Math.max(0, shown)).flatMap((pair) => {
    const finding = findings.get(pair.finding_id);
    return finding === undefined ? [] : [{ pair, finding }];
  });
  if (pairs.length === 0) return null;

  return (
    <section className="hif-reveal" aria-labelledby="hif-reveal-title">
      <h2 id="hif-reveal-title" className="hif-reveal__title">
        Antes y después del ingreso
      </h2>
      <ol className="hif-reveal__pairs">
        {pairs.map(({ pair, finding }) => (
          <li key={`${pair.finding_id}-${pair.sea_obs_id}`} className="hif-reveal__pair">
            <article className="hif-reveal__card" data-side="agent">
              <h3 className="hif-reveal__label">Advertencia del agente (antes del ingreso)</h3>
              <p className="hif-reveal__text">{finding.advice}</p>
              <p className="hif-reveal__meta">
                {finding.where === null
                  ? "No encontrado en la DIA"
                  : `Dónde en la DIA: ${finding.where}`}
              </p>
            </article>
            <span className="hif-reveal__link">
              <span aria-hidden="true">↔</span> coincide
            </span>
            <article className="hif-reveal__card" data-side="sea">
              <h3 className="hif-reveal__label">Lo que el SEA observó meses después</h3>
              <blockquote className="hif-reveal__text">{pair.sea_text}</blockquote>
              <p className="hif-reveal__meta">Observación {pair.sea_obs_id} (extracto)</p>
            </article>
          </li>
        ))}
      </ol>
      <p className="hif-reveal__caption">
        Coincidencias juzgadas por un modelo; los pares mostrados, verificados a mano.
      </p>
    </section>
  );
}
