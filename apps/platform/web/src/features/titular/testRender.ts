// Renders case 42 as its titular sees it, inside the stand-in frame and a toast provider.
import { renderWithQuery } from "@hif/web/testing";
import { ToastProvider } from "@hif/web/ui";
import { createElement } from "react";

import { CaseView, type HistorySlot } from "./CaseView";
import { StubFrame } from "./testFrame";

export function renderCase(onBack: () => void, history?: HistorySlot) {
  return renderWithQuery(
    createElement(
      ToastProvider,
      null,
      createElement(CaseView, { caseId: 42, frame: StubFrame, history, onBack })
    )
  );
}
