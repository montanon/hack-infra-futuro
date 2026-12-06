import type { HTMLAttributes, ReactNode } from "react";

import { cx } from "./cx";

interface CardProps extends Omit<HTMLAttributes<HTMLElement>, "title"> {
  title?: ReactNode;
  description?: ReactNode;
  /** Placed at the header's end: a badge, a button. */
  actions?: ReactNode;
  /** Lifts on hover: for a card that opens something. */
  interactive?: boolean;
  variant?: "solid" | "glass";
}

export function Card({
  title,
  description,
  actions,
  interactive = false,
  variant = "solid",
  className,
  children,
  ...rest
}: CardProps) {
  const header = title !== undefined || description !== undefined || actions !== undefined;
  return (
    <section
      {...rest}
      className={cx("hif-card", className)}
      data-interactive={interactive}
      data-variant={variant}
    >
      {header && (
        <header className="hif-card__header">
          <div>
            {title !== undefined && <h3 className="hif-card__title">{title}</h3>}
            {description !== undefined && <p className="hif-card__description">{description}</p>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}
