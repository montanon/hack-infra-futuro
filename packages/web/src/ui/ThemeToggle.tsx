import { useEffect, useState } from "react";

import { applyTheme, ICON, NAME, NEXT, stored, type Theme } from "./theme";

/** Cycles system → light → dark, and remembers the choice. */
export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(stored);
  useEffect(() => {
    applyTheme(theme);
  }, [theme]);
  return (
    <button
      type="button"
      className="hif-theme-toggle"
      aria-label={`Tema: ${NAME[theme]}. Cambiar a ${NAME[NEXT[theme]]}`}
      title={`Tema: ${NAME[theme]}`}
      onClick={() => {
        setTheme(NEXT[theme]);
      }}
    >
      <span aria-hidden="true">{ICON[theme]}</span>
    </button>
  );
}
