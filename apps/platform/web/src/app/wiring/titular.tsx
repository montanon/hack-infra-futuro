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
  {
    // The assisted DIA filing: the agent reviews each field as the titular writes (HIF-246).
    id: "nuevo-ingreso",
    label: "Nuevo ingreso",
    roles: ["titular"],
    // An edited chapter is reviewed live through the feature's data.ts; the recorded run keeps
    // working without it (the field shows the client's message when the agent is unavailable).
    view: lazy(() =>
      import("@/features/precedents").then(({ IngresoForm, liveReview }) => ({
        default: () => <IngresoForm liveReview={liveReview} />,
      }))
    ),
  },
  {
    // The blind test of ST5's DIA against comparable precedents (HIF-246): the proof for the
    // judges, not a titular step, so no tab; Nuevo ingreso links to it, and the address opens it.
    id: "prueba-ciega",
    label: "Prueba ciega",
    roles: ["titular"],
    bar: "none",
    view: lazy(() => import("@/features/precedents").then((m) => ({ default: m.ReviewScreen }))),
  },
];
