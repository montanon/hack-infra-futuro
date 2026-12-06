// The theme on <html data-theme>, which tokens.css reads; "system" follows the OS.
export type Theme = "system" | "light" | "dark";

const KEY = "hif-theme";
export const NEXT: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };
export const NAME: Record<Theme, string> = { system: "sistema", light: "claro", dark: "oscuro" };
export const ICON: Record<Theme, string> = { system: "◐", light: "☀", dark: "☾" };

// Storage can be blocked (private mode, a policy) or full: then the choice lasts only this visit.
function read(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

function write(theme: Theme) {
  try {
    if (theme === "system") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, theme);
  } catch {
    // Not remembered; the page still shows the theme.
  }
}

export function stored(): Theme {
  const value = read();
  return value === "light" || value === "dark" ? value : "system";
}

/** Applies a theme to <html data-theme> (tokens.css reads it) and remembers it. */
export function applyTheme(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
  write(theme);
}

/** Applies the remembered theme. Call it in main.tsx before rendering, so the page never flashes. */
export function restoreTheme() {
  applyTheme(stored());
}
