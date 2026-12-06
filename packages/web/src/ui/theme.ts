// The theme on <html data-theme>, which tokens.css reads; "system" follows the OS.
export type Theme = "system" | "light" | "dark";

const KEY = "hif-theme";
export const NEXT: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };
export const NAME: Record<Theme, string> = { system: "sistema", light: "claro", dark: "oscuro" };
export const ICON: Record<Theme, string> = { system: "◐", light: "☀", dark: "☾" };

export function stored(): Theme {
  const value = typeof localStorage === "undefined" ? null : localStorage.getItem(KEY);
  return value === "light" || value === "dark" ? value : "system";
}

/** Applies a theme to <html data-theme> (tokens.css reads it); "system" follows the OS. */
export function applyTheme(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") {
    delete root.dataset.theme;
    localStorage.removeItem(KEY);
  } else {
    root.dataset.theme = theme;
    localStorage.setItem(KEY, theme);
  }
}
