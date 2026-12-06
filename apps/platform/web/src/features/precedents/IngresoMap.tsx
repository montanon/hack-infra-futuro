// "Nuevo ingreso"'s map (HIF-246): where the project is, beside its data. It reuses the blind
// test's inset (the same layers): the site with its halo once the draft has a comuna, and the
// comparable precedents lighting up when the agent starts its review. The caption is built from
// the fixture, never written by hand, and it shows even when the map itself cannot load.
import { Text } from "@hif/web/ui";
import { useEffect, useState } from "react";

import { OTHER_COMUNA, SEARCHING, SEARCH_MS, comparablesCaption, sameComuna } from "./ingresoDraft";
import { PrecedentMapInset } from "./PrecedentMapInset";
import type { PrecedentsFixture } from "./types";
import { prefersReducedMotion } from "./useFieldReview";

import "./screen.css";

interface IngresoMapProps {
  fixture: PrecedentsFixture;
  /** The comuna the draft says, as typed. */
  comuna: string;
  /** The titular asked the agent to review: the search for comparables starts. */
  searched: boolean;
  /** Leave the basemap out (tests, or a screen with no WebGL to spare); the caption stays. */
  map?: boolean;
}

export function IngresoMap({ fixture, comuna, searched, map = true }: IngresoMapProps) {
  const [found, setFound] = useState(false);

  useEffect(() => {
    if (!searched || found) return;
    const timer = window.setTimeout(
      () => {
        setFound(true);
      },
      prefersReducedMotion() ? 0 : SEARCH_MS
    );
    return () => {
      window.clearTimeout(timer);
    };
  }, [searched, found]);

  if (comuna.trim() === "") return null;
  if (!sameComuna(comuna, fixture.subject.comuna)) {
    return (
      <Text tone="muted" size="sm">
        {OTHER_COMUNA}
      </Text>
    );
  }
  return (
    <div className="hif-ingreso__map">
      {map && (
        <PrecedentMapInset fixture={fixture} playback={{ phase: found ? "funnel" : "intro" }} />
      )}
      {searched && (
        <p className="hif-ingreso__map-caption" role="status" data-found={found}>
          {found ? comparablesCaption(fixture) : SEARCHING}
        </p>
      )}
    </div>
  );
}
