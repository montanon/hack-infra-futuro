import { useEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from "react";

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
 * typing filters it in natural language. Arrows move, Enter selects, Escape closes, and the
 * list also closes when the click lands outside or focus leaves — otherwise it would overlay
 * the map and swallow its clicks. What the consulta sends to the API is always the chosen
 * entry's letter — never the typed text.
 *
 * The root is a plain div, never a label wrapping the list: a click on non-interactive
 * content inside a label is forwarded to the control (the label's activation behavior), so a
 * list inside the label re-opened itself right after the option's own click closed it — the
 * real-browser bug of HIF-159 that jsdom cannot see. The label associates by `htmlFor`.
 */
export function TipologiaCombobox({ value, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement | null>(null);

  const options = TIPOLOGIAS.filter((t) => matches(t, query));

  const close = () => {
    setOpen(false);
    setQuery("");
    setActive(0);
  };

  const select = (tipologia: Tipologia) => {
    onChange(tipologia);
    close();
  };

  const expand = () => {
    if (!open) {
      setOpen(true);
      setQuery("");
      setActive(0);
    }
  };

  // A mousedown outside the component closes the list. Containment is checked on mousedown,
  // before the option's click: a press inside (an option) never closes the list, so the
  // click that follows still selects.
  useEffect(() => {
    if (!open) return undefined;
    const onMouseDown = (event: MouseEvent) => {
      if (event.target instanceof Node && !rootRef.current?.contains(event.target)) {
        close();
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    return () => {
      document.removeEventListener("mousedown", onMouseDown);
    };
  }, [open]);

  const onBlur = (event: FocusEvent<HTMLInputElement>) => {
    // Close only when focus lands on a real element outside (Tab away). Clicking an option
    // blurs with relatedTarget null — that click is handled by the option itself, and a
    // click elsewhere is already closed by the mousedown listener above.
    if (event.relatedTarget instanceof Node && !rootRef.current?.contains(event.relatedTarget)) {
      close();
    }
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      close();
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
    <div className="tipologia-combobox" ref={rootRef}>
      <label htmlFor="tipologia-input">Tipología</label>
      <input
        id="tipologia-input"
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
        onBlur={onBlur}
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
    </div>
  );
}
