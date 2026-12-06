import { Notice, Skeleton, TextInput } from "@hif/web/ui";
import { useMemo, useState } from "react";

import { useFileAdenda, type Case, type Icsara } from "../data";
import { answeredCount, type Answers } from "../draft";
import { ChapterNav } from "./ChapterNav";
import { FilingBar } from "./FilingBar";
import { ObservationList } from "./ObservationList";
import { AnswersHeader, LoadFailed } from "./AnswersHeader";
import { useServerAnswers } from "./useServerAnswers";
import { PAGE_SIZE, chaptersOf, latestRoundFiled, select, type Filter, type View } from "./rounds";

interface Props {
  current: Case;
  icsara: Icsara;
  expedienteUrl: string | null;
}

const FILTERS: { id: Filter; label: (pending: number, answered: number) => string }[] = [
  { id: "pending", label: (pending) => `Sin responder (${String(pending)})` },
  { id: "answered", label: (_, answered) => `Respondidas (${String(answered)})` },
  { id: "all", label: () => "Todas" },
];

/** The server takes answers only while a simulated or live case awaits the Adenda. */
const takesAnswers = (current: Case) =>
  current.mode !== "replay" && current.state === "awaiting_adenda";

/** One ICSARA's observations to answer: chapters, filter, search, 25 a page, and the filing bar. */
export function Workspace({ current, icsara, expedienteUrl }: Props) {
  const replay = current.mode === "replay";
  const { answers, setAnswer, state, tooLong, retry, saved, editable } = useServerAnswers(
    current.id,
    icsara.id,
    takesAnswers(current)
  );
  const fileAdenda = useFileAdenda(current.id);
  const [view, setView] = useState<View>({ chapter: null, filter: "all", query: "" });
  const [page, setPage] = useState(1);
  // The filter reads the answers as they were when the view last changed, so a box being typed
  // into under "Sin responder" does not vanish under the cursor.
  const [seen, setSeen] = useState<Answers>(answers);

  const observations = icsara.observations;
  const chapters = useMemo(() => chaptersOf(observations), [observations]);
  const allIds = useMemo(() => observations.map((o) => o.id), [observations]);
  const answered = answeredCount(answers, allIds);
  const filed = fileAdenda.data?.ok === true || latestRoundFiled(current);
  const readOnly = !editable || filed;

  const scope =
    view.chapter === null ? allIds : (chapters.find((c) => c.no === view.chapter)?.ids ?? []);
  const scopeAnswered = answeredCount(answers, scope);
  const shown = useMemo(() => select(observations, view, seen), [observations, view, seen]);
  const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE));
  const onPage = Math.min(page, pages);

  if (saved.isPending) return <Skeleton lines={3} label="Cargando tus respuestas" />;

  const change = (next: Partial<View>) => {
    setView({ ...view, ...next });
    setSeen(answers);
    setPage(1);
  };

  return (
    <div className="icsara">
      <AnswersHeader
        icsara={icsara}
        answered={answered}
        total={allIds.length}
        status={state}
        onRetry={() => {
          void retry();
        }}
      />
      <LoadFailed failed={saved.isError} onRetry={() => void saved.refetch()} />
      {replay && (
        <Notice tone="info" title="Expediente real: solo lectura">
          <p>Puedes leer las observaciones que el SEA hizo en este caso, no responderlas.</p>
        </Notice>
      )}
      <div className="icsara__layout">
        <ChapterNav
          chapters={chapters}
          answers={answers}
          total={allIds.length}
          answered={answered}
          selected={view.chapter}
          onSelect={(chapter) => {
            change({ chapter });
          }}
        />
        <div className="icsara__main">
          <div className="icsara__tools">
            <TextInput
              type="search"
              label="Buscar en las observaciones"
              value={view.query}
              onChange={(event) => {
                change({ query: event.target.value });
              }}
            />
            <div className="icsara__chips" role="group" aria-label="Mostrar">
              {FILTERS.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  className="icsara__chip"
                  aria-pressed={view.filter === f.id}
                  onClick={() => {
                    change({ filter: f.id });
                  }}
                >
                  {f.label(scope.length - scopeAnswered, scopeAnswered)}
                </button>
              ))}
            </div>
          </div>
          <ObservationList
            observations={shown.slice((onPage - 1) * PAGE_SIZE, onPage * PAGE_SIZE)}
            answers={answers}
            readOnly={readOnly}
            tooLong={tooLong}
            onAnswer={setAnswer}
            page={onPage}
            pages={pages}
            onPage={setPage}
            expedienteUrl={expedienteUrl}
          />
        </div>
      </div>
      {!replay && (
        <FilingBar
          current={current}
          round={icsara.sequence}
          mutation={fileAdenda}
          filed={filed}
          pending={allIds.length - answered}
        />
      )}
    </div>
  );
}
