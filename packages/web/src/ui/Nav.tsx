import type { MouseEvent } from "react";

export interface NavItem {
  id: string;
  label: string;
  href: string;
}

interface NavProps {
  /** Names the navigation for screen readers ("Pantallas"). */
  label: string;
  items: NavItem[];
  /** The id of the screen on show. */
  current: string;
  /** Switch screens without a reload. A click with a modifier (new tab) still follows the link. */
  onNavigate?: (id: string) => void;
}

function plainClick(event: MouseEvent) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey;
}

/** The screen list in the top bar. Plain links: every screen has an address. */
export function Nav({ label, items, current, onNavigate }: NavProps) {
  return (
    <nav className="hif-nav" aria-label={label}>
      {items.map((item) => (
        <a
          key={item.id}
          className="hif-nav__link"
          href={item.href}
          aria-current={item.id === current ? "page" : undefined}
          onClick={(event) => {
            if (!onNavigate || !plainClick(event)) return;
            event.preventDefault();
            onNavigate(item.id);
          }}
        >
          {item.label}
        </a>
      ))}
    </nav>
  );
}
