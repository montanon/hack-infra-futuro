// The ficha's header chips and its "¿En qué va?" block: what CaseFrame shows above the role's tabs.
import { Badge, Card, Grid, Stack, Stat } from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Case, Project } from "@/api/client";

import { caseKind, KIND_BADGE } from "./caseFacts";
import {
  evaluation,
  fichaOf,
  icsaraRounds,
  instrumentName,
  legalTerm,
  LEY_19300_URL,
} from "./ficha";
import { ProcessRibbon } from "./ProcessRibbon";
import { SourceLink } from "./ProjectFacts";

interface FichaProps {
  caseData: Case;
  project: Project | null;
  expedienteName: string | null;
}

/** EXPEDIENTE REAL / SIMULACIÓN, listing status, instrument, typology and "5 regiones · 35 comunas". */
export function FichaChips({ caseData, project, expedienteName }: FichaProps) {
  const kind = caseKind(caseData.mode);
  const ficha = fichaOf(project, caseData.history, expedienteName);
  const chips = [
    ficha.listingStatus,
    ficha.instrument === null ? null : instrumentName(ficha.instrument),
    ficha.typology,
    ficha.place,
  ].filter((chip) => chip !== null);
  if (kind === null && chips.length === 0) return null;
  return (
    <Stack direction="row" gap={2} style={{ flexWrap: "wrap" }} aria-label="Datos del expediente">
      {kind !== null && (
        <Badge tone={kind === "real" ? "info" : "warning"}>{KIND_BADGE[kind]}</Badge>
      )}
      {chips.map((chip) => (
        <Badge key={chip}>{chip}</Badge>
      ))}
    </Stack>
  );
}

const fmt = (n: number) => new Intl.NumberFormat("es-CL", { useGrouping: "always" }).format(n);

function Source({ url, children }: { url: string | null; children?: ReactNode }) {
  return (
    <>
      {children}
      {children !== undefined && url !== null && " · "}
      <SourceLink url={url} label="Fuente" />
    </>
  );
}

interface WhereItStandsProps extends FichaProps {
  /** A line under the ribbon's current stage. */
  note?: ReactNode;
  today: Date;
}

/** "¿En qué va?": the ribbon, the days in evaluation against the legal term, and the ICSARA rounds. */
export function WhereItStands({
  caseData,
  project,
  expedienteName,
  note,
  today,
}: WhereItStandsProps) {
  const { expediente, instrument, url } = fichaOf(project, caseData.history, expedienteName);
  const ownSource = caseData.mode === "simulation" ? null : url;
  const days = evaluation(caseData, expediente, today);
  const rounds = icsaraRounds(caseData.history);
  return (
    <Card title="¿En qué va?">
      <Stack gap={4}>
        <ProcessRibbon state={caseData.state} history={caseData.history} note={note} />
        <Grid>
          {days !== null && (
            <Stat
              label="días en evaluación ambiental"
              value={fmt(days.days)}
              hint={
                <Source url={ownSource}>
                  {days.to === null
                    ? `Desde el ${days.from}, días corridos hasta hoy`
                    : `Del ${days.from} al ${days.to}, días corridos`}
                </Source>
              }
            />
          )}
          {instrument !== null && (
            <Stat
              label="plazo legal de evaluación"
              value={legalTerm(instrument).value}
              hint={<Source url={LEY_19300_URL}>{legalTerm(instrument).hint}</Source>}
            />
          )}
          <Stat
            label="rondas de preguntas del SEA (ICSARA)"
            value={fmt(rounds)}
            hint={caseData.mode === "simulation" ? "En esta simulación" : <Source url={url} />}
          />
        </Grid>
      </Stack>
    </Card>
  );
}
