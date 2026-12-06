import type { ReactNode } from "react";

import type { Tone } from "./cx";

interface NoticeProps {
  tone?: Exclude<Tone, "neutral">;
  title: ReactNode;
  children?: ReactNode;
}

/** A message in the flow of the page. Danger and warning are announced (role="alert"). */
export function Notice({ tone = "info", title, children }: NoticeProps) {
  const urgent = tone === "danger" || tone === "warning";
  return (
    <div className="hif-notice" data-tone={tone} role={urgent ? "alert" : "status"}>
      <p className="hif-notice__title">{title}</p>
      {children !== undefined && <div className="hif-notice__body">{children}</div>}
    </div>
  );
}
