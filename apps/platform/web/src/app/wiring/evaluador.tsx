// The evaluador's screens: the feature composed with the shared case list and case page, and what
// other features own (the follow button).
import { lazy } from "react";

import type { Screen } from "../screens";

export const EVALUADOR_SCREENS: Screen[] = [
  {
    id: "evaluador",
    label: "Casos",
    roles: ["evaluador"],
    view: lazy(async () => {
      const [
        evaluador,
        { FollowButton },
        { CaseTimeline, LoadedCaseFrame },
        { CaseWorkspace },
        { simulateFromHere },
      ] = await Promise.all([
        import("@/features/evaluador"),
        import("@/features/notifications"),
        import("../case"),
        import("../workspace"),
        import("./replay"),
      ]);
      const { EvaluadorScreen, caseSource, evaluadorNextMove, frameLoaders } = evaluador;
      const { startSimulation } = evaluador;
      const loaders = frameLoaders("sea");
      return {
        default: () => (
          <EvaluadorScreen
            workspace={({ onOpen, actions }) => (
              <CaseWorkspace
                role="evaluador"
                source={caseSource}
                nextMove={evaluadorNextMove}
                onOpen={onOpen}
                actions={actions}
              />
            )}
            caseFrame={({ caseId, onBack, children }) => (
              <LoadedCaseFrame
                caseId={caseId}
                loaders={loaders}
                breadcrumb={[{ label: "Casos", onClick: onBack }]}
                follow={<FollowButton caseId={caseId} />}
              >
                {children}
              </LoadedCaseFrame>
            )}
            timeline={(parts) => <CaseTimeline {...parts} />}
            // A real expediente: "Simular desde aquí" under its read-only note (nothing otherwise).
            nowExtra={(caseData) => simulateFromHere(caseData, startSimulation)}
          />
        ),
      };
    }),
  },
  {
    id: "vista-actores",
    label: "Vista por actor",
    roles: ["evaluador"],
    view: lazy(() =>
      import("@/features/evaluador").then((m) => ({ default: m.VistaActoresScreen }))
    ),
  },
  {
    // The same blind-test run, read by the evaluador as a review guide (HIF-246).
    id: "guia-revision",
    label: "Guía de revisión",
    roles: ["evaluador"],
    view: lazy(() => import("@/features/precedents").then((m) => ({ default: m.EvaluadorGuide }))),
  },
];
