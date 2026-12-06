// The top bar's two faces: the public site (inicio, mapa, ingresar) for everyone, and a role's
// application (its own screens, then the map). Pure: App renders what this returns.
import { ROLE_HOME, type Role, SIGN_IN_SCREEN } from "./roles";
import type { Screen } from "./screens";

/** The public site's home: the landing. */
export const PUBLIC_HOME = "inicio";

export interface BarLink {
  /** The screen it opens. */
  id: string;
  label: string;
  /** It leaves the role's application for the public site. */
  leavesRole: boolean;
}

export interface Bar {
  kind: "public" | "app";
  /** Where the brand goes. */
  home: string;
  /** The nav, in order. */
  items: { id: string; label: string }[];
  /** The button at the end: the way in, the way to the viewer's space, or back to the site. */
  link: BarLink;
}

/** The screen belongs to the application for a viewer with a role. */
function inApp(screen: Screen): boolean {
  return screen.roles !== undefined || screen.bar === "both";
}

/**
 * The bar for a viewer of `role` on `currentId`, given the screens that viewer sees. Inicio and
 * ingresar always show the public bar; a role's screens and the map show the application's.
 */
export function shellBar(
  visible: readonly Screen[],
  role: Role | null,
  currentId: string | undefined
): Bar {
  const current = visible.find((s) => s.id === currentId);
  const item = (s: Screen) => ({ id: s.id, label: s.label });
  if (role !== null && current !== undefined && inApp(current)) {
    const own = visible.filter((s) => s.roles?.includes(role) === true && s.bar !== "none");
    const shared = visible.filter((s) => s.roles === undefined && s.bar === "both");
    return {
      kind: "app",
      home: ROLE_HOME[role],
      items: [...own, ...shared].map(item),
      link: { id: PUBLIC_HOME, label: "Sitio público", leavesRole: true },
    };
  }
  return {
    kind: "public",
    home: PUBLIC_HOME,
    items: visible.filter((s) => s.roles === undefined && s.bar !== "none").map(item),
    link:
      role === null
        ? { id: SIGN_IN_SCREEN, label: "Ingresar", leavesRole: false }
        : { id: ROLE_HOME[role], label: "Ir a mi espacio", leavesRole: false },
  };
}

/** Each role's name in the demo role switch. */
export const ROLE_LABEL: Record<Role, string> = {
  vecino: "Vecino",
  titular: "Titular",
  evaluador: "Evaluador",
};

/**
 * Where the demo role switch goes: `role`'s home, keeping the case (`?caso=`) and the rest of the
 * address, so the same expediente opens in the other role's view. `?rol=` is dropped: it would win
 * over the role just picked.
 */
export function roleSwitchAddress(href: string, role: Role): string {
  const address = new URL(href);
  address.searchParams.set("screen", ROLE_HOME[role]);
  address.searchParams.delete("rol");
  return address.toString();
}
