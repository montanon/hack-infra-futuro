// The evaluador's screens: the feature composed with the shared case list and case page, and what
// other features own (the follow button).
import { Stack } from "@hif/web/ui";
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
                {(caseData) => (
                  <Stack gap={4}>
                    {/* A real expediente: "Simular desde aquí" above the tabs (nothing otherwise). */}
                    {simulateFromHere(caseData, startSimulation)}
                    {children(caseData)}
                  </Stack>
                )}
              </LoadedCaseFrame>
            )}
            timeline={(parts) => <CaseTimeline {...parts} />}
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
];
