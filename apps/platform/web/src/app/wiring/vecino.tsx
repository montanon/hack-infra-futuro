// The vecino's screens: the feature composed with the shared case page and workspace, and with
// what other features own (the follow button).
import { lazy } from "react";

import { CaseTimeline, LoadedCaseFrame } from "../case";
import type { Screen } from "../screens";
import { CaseWorkspace } from "../workspace";

export const VECINO_SCREENS: Screen[] = [
  {
    id: "vecino",
    label: "Mis proyectos",
    roles: ["vecino"],
    view: lazy(async () => {
      const [vecino, { FollowButton }] = await Promise.all([
        import("@/features/vecino"),
        import("@/features/notifications"),
      ]);
      const { VecinoScreen, caseFrameLoaders, vecinoWorkspace, describeStep, actorLabel } = vecino;
      const { source, nextMove } = vecinoWorkspace();
      return {
        default: () => (
          <VecinoScreen
            workspace={(open) => (
              <CaseWorkspace
                role="vecino"
                source={source}
                nextMove={nextMove}
                onOpen={open}
                actions={<a href="?screen=mapa">Buscar en el mapa</a>}
              />
            )}
            frame={({ caseId, onBack, projectInRail, children }) => (
              <LoadedCaseFrame
                caseId={caseId}
                loaders={caseFrameLoaders}
                projectInRail={projectInRail}
                breadcrumb={[{ label: "Proyectos que sigo", onClick: onBack }]}
                follow={<FollowButton caseId={caseId} label="Seguir este proyecto" />}
              >
                {children}
              </LoadedCaseFrame>
            )}
            timeline={(history) => (
              <CaseTimeline history={history} describe={describeStep} actorLabel={actorLabel} />
            )}
          />
        ),
      };
    }),
  },
];
