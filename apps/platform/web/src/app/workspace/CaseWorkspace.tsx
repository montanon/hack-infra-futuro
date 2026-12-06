import {
  Badge,
  Button,
  type Column,
  EmptyState,
  FilterChips,
  Notice,
  PageHeader,
  Select,
  Skeleton,
  Stack,
  Table,
  TextInput,
  useToast,
} from "@hif/web/ui";
import { type ReactNode, useState } from "react";

import type { CaseFilters, CaseSummary } from "@/api/client";

import { ROLE_ACTOR, ROLE_HOME, type Role } from "../roles";
import {
  type ChipId,
  collapse,
  deadlineText,
  defaultNextMove,
  instrumentOf,
  keeps,
  matches,
  modeLabel,
  type NextMoveFn,
  originLine,
  type SortKey,
  sortRows,
  rowOf,
  type WorkspaceRow,
} from "./rows";
import { stageChip } from "./stages";
import { type CaseSource, useSetFollowing, useWorkspace } from "./useWorkspace";
import "./workspace.css";

export interface CaseWorkspaceProps {
  role: Role;
  /** The API calls, from the role's data code (app/ never calls src/api itself). */
  source: CaseSource;
  /** The role's own columns, after the shared ones. */
  columns?: Column<WorkspaceRow>[];
  /** The role's "Te toca" rule; by default, the first enabled move of the ordinary procedure. */
  nextMove?: NextMoveFn;
  /** Narrows the list, e.g. `{ mode: "simulation" }`. Always at most 100 cases. */
  filters?: Omit<CaseFilters, "limit">;
  title?: ReactNode;
  /** In the header, e.g. "Reproducir un caso real". */
  actions?: ReactNode;
  /** Opens a case; by default the role's home with `?caso=` (a new history entry). */
  onOpen?: (caseId: number) => void;
}

const TITLE: Record<Role, string> = {
  vecino: "Proyectos que sigo",
  titular: "Mis proyectos",
  evaluador: "Casos",
};

const FIRST_CHIP: Record<Role, ChipId> = {
  vecino: "seguidos",
  titular: "tetoca",
  evaluador: "tetoca",
};

const EMPTY: Record<ChipId, { title: string; description: string }> = {
  tetoca: {
    title: "Nada te espera por ahora",
    description: "En «Todos» ves el resto de los proyectos.",
  },
  seguidos: {
    title: "Aún no sigues ningún proyecto",
    description: "Marca la estrella de un proyecto en «Todos» para seguirlo.",
  },
  todos: { title: "Aún no hay proyectos", description: "Cuando haya uno, aparecerá aquí." },
};

const SORTS = [
  { value: "plazo", label: "Plazo" },
  { value: "paso", label: "Último paso" },
  { value: "nombre", label: "Nombre" },
];

/** Opens `?screen=<home>&caso=<id>` as a new history entry; screens listen for popstate. */
function openInAddress(home: string, caseId: number) {
  const address = new URL(window.location.href);
  address.searchParams.set("screen", home);
  address.searchParams.set("caso", String(caseId));
  window.history.pushState(null, "", address);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/**
 * Every role's list of projects (critique 4): search, Te toca / Seguidos / Todos, sort, a star to
 * follow, and older simulations of a project folded away. A row opens the case in the role's home.
 */
export function CaseWorkspace({
  role,
  source,
  columns = [],
  nextMove = defaultNextMove,
  filters = {},
  title = TITLE[role],
  actions,
  onOpen,
}: CaseWorkspaceProps) {
  const { list, detail, followed } = useWorkspace(source, ROLE_ACTOR[role], filters);
  const [chip, setChip] = useState<ChipId>(FIRST_CHIP[role]);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<SortKey>("plazo");
  // Stars clicked here, shown at once while the API catches up.
  const [starred, setStarred] = useState(new Map<number, boolean>());
  const setFollowing = useSetFollowing(source);
  const toast = useToast();

  const header = <PageHeader title={title} actions={actions} />;
  if (list.isPending || list.isError) {
    return (
      <Stack gap={4}>
        {header}
        {list.isPending ? (
          <Skeleton lines={6} label="Cargando proyectos" />
        ) : (
          <Notice tone="danger" title="No pudimos cargar los proyectos">
            <Button size="sm" onClick={() => void list.refetch()}>
              Reintentar
            </Button>
          </Notice>
        )}
      </Stack>
    );
  }

  const known = { details: detail.data, follows: followed.data, starred, nextMove };
  const toRow = (summary: CaseSummary) => rowOf(summary, known);

  const star = (row: WorkspaceRow) => {
    const caseId = row.summary.id;
    const next = row.following !== true;
    setStarred((old) => new Map(old).set(caseId, next));
    setFollowing.mutate(
      { caseId, following: next },
      {
        onError: () => {
          setStarred((old) => new Map(old).set(caseId, !next));
          toast({
            tone: "error",
            title: next
              ? "No se pudo seguir el proyecto"
              : "No se pudo dejar de seguir el proyecto",
            body: "Intenta de nuevo en un momento.",
          });
        },
      }
    );
  };

  const all = list.data;
  const found = all.filter((s) => matches(s, query)).map(toRow);
  const count = (id: ChipId) => found.filter((r) => keeps(id, r)).length;
  const kept = new Set(found.filter((r) => keeps(chip, r)).map((r) => r.summary.id));
  const { main, older } = collapse(all.filter((s) => kept.has(s.id)));
  const byId = new Map(found.map((r) => [r.summary.id, r]));
  const rowsOf = (list: CaseSummary[]) =>
    sortRows(list, sort).flatMap((s) => {
      const row = byId.get(s.id);
      return row ? [row] : [];
    });
  const open = (row: WorkspaceRow) => {
    if (onOpen) onOpen(row.summary.id);
    else openInAddress(ROLE_HOME[role], row.summary.id);
  };
  const table = [...baseColumns(star), ...columns];

  const empty = emptyState(all.length, query.trim(), chip);

  return (
    <Stack gap={4}>
      {header}
      <div className="hif-workspace__tools">
        <TextInput
          type="search"
          label="Buscar por nombre o ID SEIA"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
          }}
        />
        <Select
          label="Ordenar por"
          options={SORTS}
          value={sort}
          onChange={(e) => {
            setSort(e.target.value as SortKey);
          }}
        />
      </div>
      <FilterChips
        label="Filtrar proyectos"
        value={chip}
        onChange={(id) => {
          setChip(id as ChipId);
        }}
        options={[
          { id: "tetoca", label: "Te toca", count: count("tetoca") },
          { id: "seguidos", label: "Seguidos", count: count("seguidos") },
          { id: "todos", label: "Todos" },
        ]}
      />
      <Table
        caption="Proyectos"
        columns={table}
        rows={rowsOf(main)}
        rowKey={(r) => String(r.summary.id)}
        onRowClick={open}
        empty={older.length === 0 ? empty : undefined}
      />
      {older.length > 0 && (
        <details className="hif-workspace__older">
          <summary>Simulaciones anteriores ({older.length})</summary>
          <Table
            caption="Simulaciones anteriores"
            columns={table}
            rows={rowsOf(older)}
            rowKey={(r) => String(r.summary.id)}
            onRowClick={open}
          />
        </details>
      )}
    </Stack>
  );
}

function emptyState(total: number, query: string, chip: ChipId) {
  if (total === 0) return <EmptyState {...EMPTY.todos} />;
  if (query !== "") return <EmptyState title={`Ningún proyecto coincide con «${query}»`} />;
  return <EmptyState {...EMPTY[chip]} />;
}

/** Proyecto (star, name, instrument, mode, origin), Etapa, Plazo and Te toca. */
function baseColumns(star: (row: WorkspaceRow) => void): Column<WorkspaceRow>[] {
  return [
    {
      key: "proyecto",
      header: "Proyecto",
      render: (row) => <ProjectCell row={row} star={star} />,
    },
    {
      key: "etapa",
      header: "Etapa",
      render: ({ summary }) => {
        const stage = stageChip(summary.state);
        return (
          <Badge tone={stage.step === undefined ? "neutral" : "info"} dot>
            {stage.step === undefined ? stage.label : `${String(stage.step)}. ${stage.label}`}
          </Badge>
        );
      },
    },
    {
      key: "plazo",
      header: "Plazo",
      render: ({ summary }) => deadlineText(summary) ?? "Sin plazo abierto",
    },
    {
      key: "tetoca",
      header: "Te toca",
      render: ({ move }) =>
        move ? (
          <strong>Te toca: {move.label}</strong>
        ) : move === null ? (
          <span className="hif-workspace__muted">Nada pendiente</span>
        ) : (
          <span className="hif-workspace__muted">Abre el caso para ver</span>
        ),
    },
  ];
}

function ProjectCell({ row, star }: { row: WorkspaceRow; star: (row: WorkspaceRow) => void }) {
  const { summary } = row;
  const name = summary.project.name;
  const instrument = instrumentOf(row.detail);
  const mode = modeLabel(summary);
  const following = row.following === true;
  return (
    <div className="hif-workspace__project">
      {summary.mode !== "replay" && (
        <button
          type="button"
          className="hif-workspace__star"
          aria-pressed={following}
          aria-label={following ? `Dejar de seguir ${name}` : `Seguir ${name}`}
          onClick={() => {
            star(row);
          }}
        >
          <span aria-hidden="true">{following ? "★" : "☆"}</span>
        </button>
      )}
      <div>
        <span className="hif-workspace__name" data-testid="row-name">
          {name}
        </span>
        <div className="hif-workspace__meta">
          {instrument !== null && <Badge>{instrument}</Badge>}
          {mode !== null && (
            <Badge tone={summary.mode === "replay" ? "success" : "warning"}>{mode}</Badge>
          )}
          <span className="hif-workspace__muted">{originLine(summary, row.detail)}</span>
        </div>
      </div>
    </div>
  );
}
