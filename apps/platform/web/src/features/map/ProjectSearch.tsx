import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
} from "react";

import type { Project } from "@/map/project";

import { indexProjects, searchIndexed } from "./projectSearch";

import "./project-search.css";

export interface ProjectSearchProps {
  projects: readonly Project[];
  loading?: boolean;
  onSelect: (project: Project) => void;
}

function formatMeta(project: Project): string | null {
  const parts: string[] = [];
  if (project.seiaId !== null) parts.push(`Exp. ${String(project.seiaId)}`);
  if (project.comuna !== null && project.comuna !== "") parts.push(project.comuna);
  return parts.length > 0 ? parts.join(" · ") : null;
}

function optionId(listboxId: string, index: number): string {
  return `${listboxId}-opt-${String(index)}`;
}

function projectKey(project: Project): string {
  return `${String(project.id)}-${String(project.seiaId ?? "none")}`;
}

interface OptionProps {
  project: Project;
  id: string;
  active: boolean;
  onHighlight: () => void;
  onChoose: () => void;
}

function SuggestionOption({ project, id, active, onHighlight, onChoose }: OptionProps) {
  const meta = formatMeta(project);
  return (
    <li
      id={id}
      role="option"
      aria-selected={active}
      className={
        active ? "project-search__option project-search__option--active" : "project-search__option"
      }
      onMouseEnter={onHighlight}
      onClick={onChoose}
    >
      <span className="project-search__name">{project.name}</span>
      {meta !== null ? <span className="project-search__meta">{meta}</span> : null}
    </li>
  );
}

interface DropdownProps {
  listboxId: string;
  open: boolean;
  hasQuery: boolean;
  loading: boolean;
  matches: readonly Project[];
  activeIndex: number;
  onHighlight: (index: number) => void;
  onChoose: (project: Project) => void;
}

function SearchDropdown({
  listboxId,
  open,
  hasQuery,
  loading,
  matches,
  activeIndex,
  onHighlight,
  onChoose,
}: DropdownProps) {
  if (!open || !hasQuery) return null;
  if (matches.length === 0) {
    return (
      <p className="project-search__empty" role="status">
        {loading ? "Cargando proyectos…" : "Sin resultados"}
      </p>
    );
  }
  return (
    <ul
      id={listboxId}
      role="listbox"
      aria-label="Proyectos sugeridos"
      className="project-search__list"
    >
      {matches.map((project, i) => (
        <SuggestionOption
          key={projectKey(project)}
          id={optionId(listboxId, i)}
          project={project}
          active={i === activeIndex}
          onHighlight={() => {
            onHighlight(i);
          }}
          onChoose={() => {
            onChoose(project);
          }}
        />
      ))}
    </ul>
  );
}

function useOutsideClose(
  rootRef: React.RefObject<HTMLDivElement | null>,
  open: boolean,
  onClose: () => void
) {
  useEffect(() => {
    if (!open) return undefined;
    const onMouseDown = (event: MouseEvent) => {
      if (event.target instanceof Node && !rootRef.current?.contains(event.target)) {
        onClose();
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    return () => {
      document.removeEventListener("mousedown", onMouseDown);
    };
  }, [rootRef, open, onClose]);
}

interface KeyContext {
  open: boolean;
  showList: boolean;
  matches: readonly Project[];
  activeIndex: number;
  setOpen: (open: boolean) => void;
  setActive: React.Dispatch<React.SetStateAction<number>>;
  clear: () => void;
  choose: (project: Project) => void;
}

function handleSearchKeyDown(event: KeyboardEvent<HTMLInputElement>, ctx: KeyContext) {
  if (event.key === "Escape") {
    event.preventDefault();
    ctx.clear();
    return;
  }
  if (event.key === "ArrowDown" && ctx.matches.length > 0) {
    event.preventDefault();
    if (!ctx.open) {
      ctx.setOpen(true);
      ctx.setActive(0);
    } else {
      ctx.setActive((i) => Math.min(i + 1, ctx.matches.length - 1));
    }
    return;
  }
  if (event.key === "ArrowUp" && ctx.showList) {
    event.preventDefault();
    ctx.setActive((i) => Math.max(i - 1, 0));
    return;
  }
  if (event.key === "Enter" && ctx.showList) {
    const chosen = ctx.matches[ctx.activeIndex];
    if (chosen !== undefined) {
      event.preventDefault();
      ctx.choose(chosen);
    }
  }
}

/**
 * Floating project search box for the top of the map (HIF-273).
 *
 * Filters locally over the already-loaded `projects` (zero requests per keystroke). The root is
 * a plain div, never a label wrapping the listbox, so clicks on options never re-trigger input
 * activation in real browsers (same invariant as TipologiaCombobox / HIF-159).
 */
export function ProjectSearch({ projects, loading = false, onSelect }: ProjectSearchProps) {
  const listboxId = useId();
  const rootRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const indexed = useMemo(() => indexProjects(projects), [projects]);
  const trimmed = query.trim();
  const matches = useMemo(() => searchIndexed(indexed, trimmed), [indexed, trimmed]);

  const hasQuery = trimmed.length > 0;
  const showList = open && hasQuery && matches.length > 0;
  const activeIndex = showList ? Math.min(active, matches.length - 1) : -1;

  const choose = (project: Project) => {
    setQuery(project.name);
    setOpen(false);
    setActive(0);
    onSelect(project);
  };

  const clear = () => {
    setQuery("");
    setOpen(false);
    setActive(0);
  };

  useOutsideClose(rootRef, open, () => {
    setOpen(false);
  });

  const onBlur = (event: FocusEvent<HTMLInputElement>) => {
    if (event.relatedTarget instanceof Node && !rootRef.current?.contains(event.relatedTarget)) {
      setOpen(false);
    }
  };

  return (
    <div className="project-search" ref={rootRef}>
      <div className="project-search__field">
        <input
          ref={inputRef}
          type="text"
          className="project-search__input"
          role="combobox"
          aria-label="Buscar proyecto"
          aria-autocomplete="list"
          aria-expanded={showList}
          aria-controls={showList ? listboxId : undefined}
          aria-activedescendant={activeIndex >= 0 ? optionId(listboxId, activeIndex) : undefined}
          value={query}
          placeholder="Buscar proyecto por nombre, expediente o comuna…"
          autoComplete="off"
          spellCheck={false}
          onClick={() => {
            if (hasQuery) setOpen(true);
          }}
          onChange={(e) => {
            const next = e.target.value;
            setQuery(next);
            setActive(0);
            setOpen(next.trim().length > 0);
          }}
          onKeyDown={(event) => {
            handleSearchKeyDown(event, {
              open,
              showList,
              matches,
              activeIndex,
              setOpen,
              setActive,
              clear,
              choose,
            });
          }}
          onBlur={onBlur}
        />
        {query.length > 0 ? (
          <button
            type="button"
            className="project-search__clear"
            aria-label="Limpiar búsqueda"
            onClick={() => {
              clear();
              inputRef.current?.focus();
            }}
          >
            ×
          </button>
        ) : null}
      </div>
      <SearchDropdown
        listboxId={listboxId}
        open={open}
        hasQuery={hasQuery}
        loading={loading}
        matches={matches}
        activeIndex={activeIndex}
        onHighlight={setActive}
        onChoose={choose}
      />
    </div>
  );
}
