import { QueryView } from "@hif/web/query";
import { Button, Card, Skeleton, Stack, Text } from "@hif/web/ui";

import { useIcsaras, useSavedAnswers, type Case, type Icsara } from "../data";
import { answeredCount, localAnswerStore, type Answers } from "../draft";
import { byObservation } from "./useServerAnswers";
import { LoadFailed, NotLoaded } from "./NotLoaded";
import { issuedRounds, latestRoundFiled, pickRound } from "./rounds";

interface Props {
  current: Case;
  expedienteUrl?: string | null;
  /** Opens the tab where the observations are answered. */
  onAnswer: () => void;
}

const day = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("es-CL", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

/**
 * The ICSARA as "Ahora te toca" shows it: how many observations are loaded and answered, and the
 * way to answer them. With none loaded, the Adenda is filed right here (gap B). Nothing before the
 * SEA issues one in this case.
 */
export function IcsaraSummary({ current, expedienteUrl = null, onAnswer }: Props) {
  const round = issuedRounds(current);
  const icsaras = useIcsaras(current.id);
  if (round === 0) return null;
  if (icsaras.isError) {
    // A failed load is no reason to lose the Adenda: the retry and the filing stay.
    return <LoadFailed current={current} expedienteUrl={expedienteUrl} query={icsaras} />;
  }
  return (
    <QueryView
      query={icsaras}
      loading={<Skeleton lines={2} label="Cargando el ICSARA" />}
      errorTitle="No se pudo cargar el ICSARA"
    >
      {(list) => {
        const icsara = pickRound(list, round);
        if (icsara === undefined || icsara.observations.length === 0) {
          return <NotLoaded current={current} expedienteUrl={expedienteUrl} />;
        }
        return <Loaded current={current} icsara={icsara} onAnswer={onAnswer} />;
      }}
    </QueryView>
  );
}

function Loaded({ current, icsara, onAnswer }: Omit<Props, "expedienteUrl"> & { icsara: Icsara }) {
  const saved = useSavedAnswers(current.id, icsara.id);
  const ids = icsara.observations.map((o) => o.id);
  const filed = latestRoundFiled(current);
  // The count comes from the server; if it cannot be read, from this browser's copy.
  let source: Answers | undefined;
  if (saved.data !== undefined) source = byObservation(saved.data);
  else if (saved.isError) source = localAnswerStore(current.id, icsara.id).load();
  const answered =
    source === undefined ? "" : ` · ${String(answeredCount(source, ids))} respondidas`;
  return (
    <Card title={`Preguntas del SEA (ICSARA N° ${String(icsara.sequence)})`}>
      <Stack gap={2}>
        <Text>{`${String(ids.length)} observaciones cargadas${answered}`}</Text>
        {icsara.answer_due_on && !filed && (
          <Text tone="muted">Adenda vence el {day(icsara.answer_due_on)}</Text>
        )}
        <div>
          <Button variant={filed ? "secondary" : "primary"} onClick={onAnswer}>
            {filed || current.mode === "replay"
              ? "Ver las preguntas del SEA"
              : "Ir a responder el ICSARA"}
          </Button>
        </div>
      </Stack>
    </Card>
  );
}
