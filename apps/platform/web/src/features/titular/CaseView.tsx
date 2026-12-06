import { Tabs } from "@hif/web/ui";
import { useState, type ReactNode } from "react";

import { Timeline } from "./CaseParts";
import { Documents } from "./Documents";
import { IcsaraWorkspace } from "./icsara/IcsaraWorkspace";
import { useExpedienteUrl, type Case } from "./data";
import { NowTab } from "./NowTab";
import "./titular.css";

/** What the shared case page (app/case's LoadedCaseFrame) is given by this feature. */
export interface FrameSlotProps {
  caseId: number;
  breadcrumb: { label: string; onClick: () => void }[];
  /** The role's content, given the loaded case. */
  children: (current: Case) => ReactNode;
}

/** The shared case page, composed in by app/wiring: features never import app/ (ADR-0021). */
export type FrameSlot = (props: FrameSlotProps) => ReactNode;

/** The case's history as every role shows it (app/case's CaseTimeline), composed in by app/wiring. */
export type HistorySlot = (current: Case) => ReactNode;

interface Props {
  caseId: number;
  frame: FrameSlot;
  /** Leave out for the feature's own plain list of steps. */
  history?: HistorySlot | undefined;
  onBack: () => void;
}

const ICSARA_TAB = "icsara";

/**
 * One case as its titular sees it, inside the shared case page: Ahora te toca · Preguntas del SEA
 * (ICSARA) · Historia · Documentos (critique 2).
 */
export function CaseView({ caseId, frame, history, onBack }: Props) {
  const [tab, setTab] = useState("ahora");
  const expedienteUrl = useExpedienteUrl(caseId);
  return frame({
    caseId,
    breadcrumb: [{ label: "Mis proyectos", onClick: onBack }],
    children: (current) => (
      <Tabs
        label="Secciones del caso"
        value={tab}
        onChange={setTab}
        tabs={[
          {
            id: "ahora",
            label: "Ahora te toca",
            content: (
              <NowTab
                current={current}
                expedienteUrl={expedienteUrl}
                onAnswer={() => {
                  setTab(ICSARA_TAB);
                }}
              />
            ),
          },
          {
            id: ICSARA_TAB,
            label: "Preguntas del SEA (ICSARA)",
            content: <IcsaraWorkspace current={current} expedienteUrl={expedienteUrl} />,
          },
          {
            id: "historia",
            label: "Historia",
            content: history ? history(current) : <Timeline steps={current.history} />,
          },
          { id: "documentos", label: "Documentos", content: <Documents caseId={caseId} /> },
        ]}
      />
    ),
  });
}
