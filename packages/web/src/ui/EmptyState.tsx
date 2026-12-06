import type { ReactNode } from "react";

interface EmptyStateProps {
  title: ReactNode;
  description?: ReactNode;
  icon?: ReactNode;
  /** What the person can do next: usually a Button. */
  action?: ReactNode;
}

/** Nothing to show yet: never confuse it with an error (frontend rule 2). */
export function EmptyState({ title, description, icon, action }: EmptyStateProps) {
  return (
    <div className="hif-empty">
      {icon}
      <p className="hif-empty__title">{title}</p>
      {description !== undefined && <p>{description}</p>}
      {action !== undefined && <div className="hif-empty__action">{action}</div>}
    </div>
  );
}
