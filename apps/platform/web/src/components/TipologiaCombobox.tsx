import { useState, type KeyboardEvent } from "react";

import { TIPOLOGIAS, tipologiaLabel, type Tipologia } from "@/map/tipologias";

interface Props {
  /** The chosen tipología; null until the user picks one — free text never counts. */
  value: Tipologia | null;
  onChange: (tipologia: Tipologia) => void;
}

/** Case- and accent-insensitive, so "estacion" finds "Estaciones" and "ñ" stays reachable. */
function normalize(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function matches(tipologia: Tipologia, query: string): boolean {
  return normalize(tipologiaLabel(tipologia)).includes(normalize(query));
}

/**
 * The tipología picker (HIF-133): clicking the field opens the full catalog without typing;
 * typing filters it in natural language. Arrows move, Enter selects, Escape closes. What the
 * consulta sends to the API is always the chosen entry's letter — never the typed text.
 */
export function TipologiaCombobox({ value, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);

  const options = TIPOLOGIAS.filter((t) => matches(t, query));

  const select = (tipologia: Tipologia) => {
    onChange(tipologia);
    setOpen(false);
    setQuery("");
    setActive(0);
  };

  const expand = () => {
    if (!open) {
      setOpen(true);
      setQuery("");
      setActive(0);
    }
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      setOpen(false);
      setQuery("");
      return;
    }
    if (!open) {
      if (event.key === "ArrowDown" || event.key === "Enter") expand();
      return;
    }
    if (event.key === "ArrowDown") {
      setActive((i) => Math.min(i + 1, options.length - 1));
    } else if (event.key === "ArrowUp") {
      setActive((i) => Math.max(i - 1, 0));
    } else if (event.key === "Enter") {
      const chosen = options[active];
      if (chosen !== undefined) select(chosen);
    }
  };

  return (
    <label className="tipologia-combobox">
      Tipología
      <input
        name="tipologia"
        role="combobox"
        aria-expanded={open}
        aria-controls="tipologia-listbox"
        aria-autocomplete="list"
        aria-activedescendant={
          open && options.length > 0 ? `tipologia-option-${String(active)}` : undefined
        }
        value={open ? query : value === null ? "" : tipologiaLabel(value)}
        placeholder="Busca la tipología…"
        autoComplete="off"
        onClick={expand}
        onFocus={expand}
        onChange={(e) => {
          setQuery(e.target.value);
          setActive(0);
          setOpen(true);
        }}
        onKeyDown={onKeyDown}
      />
      {open && (
        <ul role="listbox" id="tipologia-listbox" className="tipologia-combobox__list">
          {options.map((tipologia, i) => (
            <li
              key={tipologia.letra}
              id={`tipologia-option-${String(i)}`}
              role="option"
              aria-selected={value?.letra === tipologia.letra}
              className={
                i === active
                  ? "tipologia-combobox__option tipologia-combobox__option--active"
                  : "tipologia-combobox__option"
              }
              onClick={() => {
                select(tipologia);
              }}
            >
              {tipologiaLabel(tipologia)}
            </li>
          ))}
        </ul>
      )}
    </label>
  );
}
