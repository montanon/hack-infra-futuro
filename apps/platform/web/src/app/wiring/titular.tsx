// The titular's screens: the feature composed with the shared workspace and case page (app/), and
// what other features own (the follow button).
import { lazy } from "react";

import { CaseTimeline, LoadedCaseFrame } from "../case";
import type { Screen } from "../screens";
import { CaseWorkspace } from "../workspace";

export const TITULAR_SCREENS: Screen[] = [
  {
    id: "titular",
    label: "Mis proyectos",
    roles: ["titular"],
    view: lazy(async () => {
      const [titular, { FollowButton }] = await Promise.all([
        import("@/features/titular"),
        import("@/features/notifications"),
      ]);
      const { TitularScreen, frameLoaders, workspaceSource, titularNextMove } = titular;
      const { eventLabel, actorLabel } = titular;
      return {
        default: () => (
          <TitularScreen
            home={
              <CaseWorkspace role="titular" source={workspaceSource} nextMove={titularNextMove} />
            }
            frame={({ caseId, breadcrumb, children }) => (
              <LoadedCaseFrame
                caseId={caseId}
                loaders={frameLoaders}
                breadcrumb={breadcrumb}
                follow={<FollowButton caseId={caseId} />}
              >
                {children}
              </LoadedCaseFrame>
            )}
            history={(current) => (
              <CaseTimeline
                history={current.history}
                describe={(row) =>
                  row.kind === "rejection"
                    ? `Rechazado: ${eventLabel(row.event ?? "")}`
                    : eventLabel(row.event ?? "")
                }
                actorLabel={actorLabel}
              />
            )}
          />
        ),
      };
    }),
  },
];
