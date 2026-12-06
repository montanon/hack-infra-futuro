// The case page every role shares (task 6): the frame and its parts, composed by app/wiring.
export { CaseFrame, LoadedCaseFrame, READ_ONLY_BANNER } from "./CaseFrame";
export { CaseTimeline } from "./CaseTimeline";
export { caseKind, KIND_BADGE, nextDeadline, simulationLabel } from "./caseFacts";
export { useCaseFrameData, type CaseFrameLoaders } from "./data";
export { FichaChips, WhereItStands } from "./WhereItStands";
export { FOOTER, seiaExpediente } from "./ficha";
export { ProjectFacts, ProjectRail, SourceLink, type ProjectFactsProps } from "./ProjectFacts";
export { ProcessRibbon } from "./ProcessRibbon";
export { ProjectCard } from "./ProjectCard";
export {
  caseStages,
  endedLabel,
  ENDED_HERE,
  STAGE_OF,
  STAGES,
  type CaseState,
  type HistoryRow,
  type StageId,
  type StageView,
} from "./seiaStages";
