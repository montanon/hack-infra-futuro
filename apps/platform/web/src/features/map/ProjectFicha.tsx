import { QueryView } from "@hif/web/query";
import { EmptyState, Timeline } from "@hif/web/ui";

import type { ExpedienteFicha } from "./data";
import { isFetching, useExpedienteFicha } from "./data";
import { FetchProgress } from "./FetchProgress";
import { inventoryEvents, packEvents } from "./fichaEvents";

interface Props {
  /** The e-SEIA id of the expediente the map point is drawn at (`Project.seiaId`). */
  seiaId: number;
  onClose: () => void;
}

const NO_DATA = "sin dato";

/** `US$ 123.000.000`, grouped deterministically; the raw value when it is not a number. */
function formatInvestment(value: string | null): string {
  if (value === null) return NO_DATA;
  const n = Number(value);
  if (!Number.isFinite(n)) return value;
  const grouped = Math.round(n)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `US$ ${grouped}`;
}

function formatTypology(letter: string | null, name: string | null): string {
  if (letter !== null && name !== null) return `${letter} — ${name}`;
  return letter ?? name ?? NO_DATA;
}

type Listing = ExpedienteFicha["expediente"];
type Problem = NonNullable<ExpedienteFicha["pack"]>["problems"][number];

function FichaFields({ expediente }: { expediente: Listing }) {
  return (
    <dl className="project-fields">
      <dt>Titular</dt>
      <dd>{expediente.titular_name ?? NO_DATA}</dd>
      <dt>Tipología</dt>
      <dd>{formatTypology(expediente.typology_letter, expediente.typology_name)}</dd>
      <dt>Región</dt>
      <dd>{expediente.region_label ?? NO_DATA}</dd>
      <dt>Inversión</dt>
      <dd>{formatInvestment(expediente.investment_usd)}</dd>
      <dt>Estado</dt>
      <dd>{expediente.listing_status ?? NO_DATA}</dd>
    </dl>
  );
}

function Observation({ problem }: { problem: Problem }) {
  return (
    <li>
      <p className="project-ficha-observation-head">
        ronda {problem.round} · {problem.theme}
        {problem.agency !== null ? ` — ${problem.agency}` : ""}
      </p>
      <p>{problem.summary}</p>
    </li>
  );
}

type TimelineRecord = ExpedienteFicha["records"][number];

function RecordRow({ record }: { record: TimelineRecord }) {
  return (
    <li className="project-ficha-observation">
      <p className="project-ficha-observation-head">
        {record.date ?? "sin fecha"} · {record.kind}
      </p>
      <p>{record.title}</p>
      {record.url !== null ? (
        <a href={record.url} target="_blank" rel="noreferrer">
          Ver documento
        </a>
      ) : null}
    </li>
  );
}

function FichaTimeline({ ficha, seiaId }: { ficha: ExpedienteFicha; seiaId: number }) {
  // The mined pack wins; otherwise the actuaciones the database holds (HIF-227); otherwise
  // say plainly we lack them and keep only the two dates the inventory carries (HIF-183).
  if (ficha.pack !== null) {
    return (
      <>
        <h4>Línea de tiempo</h4>
        <Timeline events={packEvents(ficha.pack)} caption="Línea de tiempo del proyecto" />
      </>
    );
  }
  const progress =
    ficha.fetch !== null ? <FetchProgress seiaId={seiaId} fetch={ficha.fetch} /> : null;
  return (
    <>
      <h4>Línea de tiempo</h4>
      {progress}
      {ficha.records.length > 0 ? (
        <ul className="project-ficha-observations" aria-label="Actuaciones del expediente">
          {ficha.records.map((record, index) => (
            <RecordRow key={`${record.date ?? "x"}-${String(index)}`} record={record} />
          ))}
        </ul>
      ) : isFetching(ficha) ? null : (
        <>
          <EmptyState
            title="Aún no tenemos las actuaciones de este expediente"
            description="El inventario solo trae las fechas de presentación y calificación."
          />
          <Timeline
            events={inventoryEvents(ficha.expediente)}
            caption="Línea de tiempo del proyecto"
          />
        </>
      )}
    </>
  );
}

function FichaObservations({ ficha }: { ficha: ExpedienteFicha }) {
  const problems = ficha.pack?.problems ?? [];
  return (
    <>
      <h4>Observaciones</h4>
      {problems.length > 0 ? (
        <ul className="project-ficha-observations" aria-label="Observaciones del expediente">
          {problems.map((problem) => (
            <Observation key={problem.id} problem={problem} />
          ))}
        </ul>
      ) : (
        <p className="project-ficha-scope">Sin observaciones cargadas del expediente.</p>
      )}
    </>
  );
}

/**
 * The project's ficha (HIF-51): the same panel a click on the map opens. It shows what the
 * inventory carries — nombre, titular, tipología, región, inversión, estado — and its
 * timeline: the mined hitos when we have the expediente's documents, the two inventory
 * dates when we do not, with an honest empty state instead of an invented history.
 */
export function ProjectFicha({ seiaId, onClose }: Props) {
  const query = useExpedienteFicha(seiaId);
  return (
    <section className="project-ficha" aria-label="Ficha del proyecto">
      <header className="project-card-header">
        <p className="project-ficha-eyebrow">Ficha del proyecto</p>
        <button type="button" aria-label="Cerrar" onClick={onClose}>
          ×
        </button>
      </header>
      <QueryView query={query} errorTitle="No se pudo cargar la ficha">
        {(ficha) => (
          <>
            <h3 className="project-ficha-name">{ficha.expediente.name}</h3>
            <FichaFields expediente={ficha.expediente} />
            <FichaTimeline ficha={ficha} seiaId={seiaId} />
            <FichaObservations ficha={ficha} />
          </>
        )}
      </QueryView>
    </section>
  );
}
