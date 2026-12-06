import type { ReactNode } from "react";

import { isShown } from "./cx";

/** One step of the trail above the title: a link, a button, or plain text. */
export interface Crumb {
  label: ReactNode;
  href?: string;
  onClick?: () => void;
}

interface PageHeaderProps {
  title: ReactNode;
  /** The way back up: "Proyectos / Kimal". The title itself is not repeated in it. */
  breadcrumb?: Crumb[];
  /** One quiet line under the title: "EIA · 5 regiones · Simulación". */
  context?: ReactNode;
  /** Placed at the end: Seguir, the primary action. */
  actions?: ReactNode;
}

function CrumbLink({ crumb }: { crumb: Crumb }) {
  if (crumb.href !== undefined)
    return (
      <a className="hif-page-header__crumb" href={crumb.href} onClick={crumb.onClick}>
        {crumb.label}
      </a>
    );
  if (crumb.onClick !== undefined)
    return (
      <button type="button" className="hif-page-header__crumb" onClick={crumb.onClick}>
        {crumb.label}
      </button>
    );
  return <span className="hif-page-header__crumb">{crumb.label}</span>;
}

/** The top of every role screen: trail, the page's one h1, a context line and its actions. */
export function PageHeader({ title, breadcrumb = [], context, actions }: PageHeaderProps) {
  return (
    <header className="hif-page-header">
      <div className="hif-page-header__text">
        {breadcrumb.length > 0 && (
          <nav aria-label="Ruta">
            <ol className="hif-page-header__trail">
              {breadcrumb.map((crumb, index) => (
                <li key={index}>
                  <CrumbLink crumb={crumb} />
                </li>
              ))}
            </ol>
          </nav>
        )}
        <h1 className="hif-page-header__title">{title}</h1>
        {isShown(context) && <p className="hif-page-header__context">{context}</p>}
      </div>
      {isShown(actions) && <div className="hif-page-header__actions">{actions}</div>}
    </header>
  );
}
