// A stand-in for the shared case page (app/case), for the feature's own tests: features never
// import app/ (ADR-0021), so the tests give CaseView a frame that just loads the case.
import { QueryView } from "@hif/web/query";

import type { FrameSlotProps } from "./CaseView";
import { useCase } from "./data";

function Loaded({ caseId, breadcrumb, children }: FrameSlotProps) {
  const found = useCase(caseId);
  return (
    <div>
      {breadcrumb.map((crumb) => (
        <button key={crumb.label} type="button" onClick={crumb.onClick}>
          {crumb.label}
        </button>
      ))}
      <QueryView query={found} errorTitle="No se pudo cargar el caso">
        {children}
      </QueryView>
    </div>
  );
}

/** The frame slot the tests pass to CaseView and TitularScreen. */
export function StubFrame(props: FrameSlotProps) {
  return <Loaded {...props} />;
}
