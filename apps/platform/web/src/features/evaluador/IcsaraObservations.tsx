import { Card, Stack, Text } from "@hif/web/ui";

import type { Case, Icsara, ParticipationWindow } from "./data";
import { ObservationAnswer, RoundAnswersNote } from "./RoundAnswers";
import { useRoundAnswers, type RoundAnswers } from "./titularAnswers";

type Observation = Icsara["observations"][number];

const day = new Intl.DateTimeFormat("es-CL", { dateStyle: "long", timeZone: "UTC" });
const onDay = (iso: string) => day.format(new Date(`${iso.slice(0, 10)}T12:00:00Z`));

const ROUND_KIND: Record<string, string> = {
  icsara: "ICSARA",
  complementario: "ICSARA complementario",
  additional: "ICSARA adicional",
};

const WINDOW_KIND: Record<string, string> = {
  pac: "Participación ciudadana",
  pac_new_round: "Nueva ronda de participación ciudadana",
  pcpi: "Consulta indígena",
  pcpi_new_round: "Nueva ronda de consulta indígena",
  indigenous_meetings: "Reuniones con pueblos indígenas",
};

/**
 * How many ICSARAs the SEA issued in this case. A simulation lists every real ICSARA of its
 * project whatever its state (services/icsara.for_case), so the rounds come from the steps.
 */
const issuedRounds = (history: Case["history"]) =>
  history.filter((s) => s.kind === "step" && s.event === "issue_icsara").length;

const cargadas = (n: number) =>
  `${String(n)} ${n === 1 ? "observación cargada" : "observaciones cargadas"}`;

const chapterLabel = (o: Observation) =>
  `Capítulo ${o.chapter_no}${o.chapter_title === null ? "" : ` · ${o.chapter_title}`}`;

/** The chapters in the order the ICSARA prints them. */
function byChapter(observations: readonly Observation[]): Observation[][] {
  const chapters = new Map<string, Observation[]>();
  for (const o of observations) {
    const list = chapters.get(o.chapter_no) ?? [];
    list.push(o);
    chapters.set(o.chapter_no, list);
  }
  return [...chapters.values()];
}

function OfficialText({ url }: { url: string | null }) {
  return (
    <Text size="sm" tone="muted">
      Texto oficial:{" "}
      {url === null ? (
        "ver el ICSARA en el expediente"
      ) : (
        <a href={url} target="_blank" rel="noreferrer">
          ver el ICSARA en el expediente
        </a>
      )}
    </Text>
  );
}

interface RoundProps {
  round: Icsara;
  url: string | null;
  /** The titular's answers to it; absent on a real expediente, answered outside the platform. */
  answers?: RoundAnswers;
}

/** A round with the titular's answers, read from the case. */
function AnsweredRound({
  caseId,
  history,
  ...rest
}: Omit<RoundProps, "answers"> & { caseId: number; history: Case["history"] }) {
  return <Round {...rest} answers={useRoundAnswers(caseId, rest.round, history)} />;
}

function Round({ round, url, answers }: RoundProps) {
  const name = `${ROUND_KIND[round.kind] ?? "ICSARA"} (ronda ${String(round.sequence)})`;
  const due =
    round.answer_due_on === null ? "" : ` · respuesta hasta el ${onDay(round.answer_due_on)}`;
  return (
    <section aria-label={name}>
      <Stack gap={2}>
        <h4 className="hif-heading" data-size="md">
          {name}
        </h4>
        <Text size="sm" tone="muted">
          {`${cargadas(round.observations.length)}${due}`}
        </Text>
        {answers !== undefined && round.observations.length > 0 && (
          <RoundAnswersNote answers={answers} ids={round.observations.map((o) => o.id)} />
        )}
        {round.observations.length === 0 && <OfficialText url={url} />}
        {byChapter(round.observations).map((chapter, i) => {
          const first = chapter[0];
          if (first === undefined) return null;
          return (
            <details key={first.chapter_no} open={i === 0}>
              <summary>
                {chapterLabel(first)} ({chapter.length})
              </summary>
              <ol aria-label={chapterLabel(first)}>
                {chapter.map((o) => (
                  <li key={o.id}>
                    <Stack gap={1}>
                      <Text>
                        Observación N° {o.number} · {chapterLabel(o)}
                      </Text>
                      {o.text === null ? (
                        <OfficialText url={url} />
                      ) : (
                        <Text size="sm">{o.text}</Text>
                      )}
                      {answers !== undefined && (
                        <ObservationAnswer answers={answers} observationId={o.id} />
                      )}
                    </Stack>
                  </li>
                ))}
              </ol>
            </details>
          );
        })}
      </Stack>
    </section>
  );
}

function windowStatus(w: ParticipationWindow): string {
  switch (w.status) {
    case "open":
      return w.closes_on === null ? "abierta" : `abierta hasta el ${onDay(w.closes_on)}`;
    case "upcoming":
      return w.opens_on === null ? "por abrir" : `abre el ${onDay(w.opens_on)}`;
    case "closed":
      return w.closed_by_sea ? "cerrada por el SEA" : "cerrada";
    case "unscheduled":
      return "sin fechas";
  }
}

const received = (n: number) =>
  n === 1 ? "1 observación ciudadana recibida" : `${String(n)} observaciones ciudadanas recibidas`;

interface Props {
  /**
   * A simulation lists every real ICSARA of its project, so only the rounds its own steps issued
   * are shown. A real (replay) case has no steps of its own and lists only its own ICSARAs.
   */
  simulation: boolean;
  history: Case["history"];
  icsaras: readonly Icsara[];
  /** The participation windows, each with the citizen observations it received. */
  windows?: readonly ParticipationWindow[];
  /** The expediente's page in e-SEIA, where the official text is; null when unknown. */
  expedienteUrl?: string | null;
  /**
   * The case whose titular answers on the platform, to show those answers; omit it for a real
   * expediente, whose Adendas were answered outside the platform.
   */
  caseId?: number;
}

/**
 * The substance the evaluador reviews: the ICSARAs issued in this case with their observations by
 * chapter, and how many citizen observations each participation window received.
 */
export function IcsaraObservations({
  simulation,
  history,
  icsaras,
  windows = [],
  expedienteUrl = null,
  caseId,
}: Props) {
  const issued = issuedRounds(history);
  const rounds = icsaras
    .filter((r) => !simulation || r.sequence <= issued)
    .sort((a, b) => a.sequence - b.sequence);
  const total = rounds.reduce((n, r) => n + r.observations.length, 0);
  const counted = windows.filter((w) => WINDOW_KIND[w.kind] !== undefined);
  return (
    <Stack gap={4}>
      <Card title="Observaciones del SEA (ICSARA)">
        {(simulation ? issued : rounds.length) === 0 ? (
          <Text tone="muted">El SEA aún no emite un ICSARA en este caso.</Text>
        ) : (
          <Stack gap={4}>
            <Text>{cargadas(total)}</Text>
            {rounds.map((round) =>
              caseId === undefined ? (
                <Round key={round.id} round={round} url={expedienteUrl} />
              ) : (
                <AnsweredRound
                  key={round.id}
                  round={round}
                  url={expedienteUrl}
                  caseId={caseId}
                  history={history}
                />
              )
            )}
          </Stack>
        )}
      </Card>
      {counted.length > 0 && (
        <Card title="Participación ciudadana">
          <ul aria-label="Observaciones ciudadanas por proceso">
            {counted.map((w) => (
              <li key={w.id}>
                <Text size="sm">
                  {WINDOW_KIND[w.kind]}
                  {w.round === null ? "" : ` (ronda ${String(w.round)})`} · {windowStatus(w)} ·{" "}
                  {received(w.observations)}
                </Text>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </Stack>
  );
}
