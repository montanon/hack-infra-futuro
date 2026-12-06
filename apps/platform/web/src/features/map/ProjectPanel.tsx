import { useState } from "react";

import { QueryView } from "@hif/web/query";
import { Badge, Button, Panel, Stack, Text } from "@hif/web/ui";

import { useProject } from "./data";

/**
 * Opens the project's case in the app, given an expediente's e-SEIA id. Resolves to false when
 * the project has no case to open. app/ supplies it, so the map never learns about roles.
 */
export type OpenProject = (seiaId: number) => Promise<boolean>;

interface Props {
  id: number;
  onClose: () => void;
  /** Without it, the panel offers no way to the case. */
  onOpenProject?: OpenProject;
}

/** One project with its expedientes, comunas and regions, from GET /api/projects/{id}. */
export function ProjectPanel({ id, onClose, onOpenProject }: Props) {
  const project = useProject(id);
  return (
    <Panel title={project.data?.name ?? "Proyecto"} onClose={onClose}>
      <QueryView query={project} errorTitle="No se pudo cargar el proyecto">
        {(p) => {
          // Expedientes come newest first: the newest one e-SEIA lists is the project's case.
          const seiaId = p.expedientes.find((e) => e.seia_id !== null)?.seia_id ?? null;
          return (
            <Stack gap={4}>
              <Text>
                {p.regions.map((r) => r.name).join(", ") || "Sin región"}
                {" · "}
                {p.comunas.map((c) => c.name).join(", ") || "Sin comuna"}
              </Text>
              {p.expedientes.map((e, i) => (
                // The API lists a project's expedientes in a fixed order; nothing in one is unique.
                <Stack key={i} gap={1}>
                  <Text>{e.name}</Text>
                  <Text tone="muted">
                    {[e.instrument, e.typology_name, e.filed_on].filter(Boolean).join(" · ")}
                  </Text>
                  {e.listing_status !== null && <Badge>{e.listing_status}</Badge>}
                </Stack>
              ))}
              {seiaId !== null && onOpenProject !== undefined && (
                <OpenButton seiaId={seiaId} open={onOpenProject} />
              )}
            </Stack>
          );
        }}
      </QueryView>
    </Panel>
  );
}

type Outcome = "idle" | "opening" | "none" | "failed";

const MESSAGE: Partial<Record<Outcome, string>> = {
  none: "Este proyecto aún no tiene un expediente para revisar aquí.",
  failed: "No pudimos abrir el proyecto. Inténtalo de nuevo.",
};

/** "Ver el proyecto": opens the project in the app (app/ decides where, by role). */
export function OpenButton({ seiaId, open }: { seiaId: number; open: OpenProject }) {
  const [outcome, setOutcome] = useState<Outcome>("idle");
  const click = () => {
    setOutcome("opening");
    open(seiaId).then(
      (opened) => {
        setOutcome(opened ? "idle" : "none");
      },
      () => {
        setOutcome("failed");
      }
    );
  };
  const message = MESSAGE[outcome];
  return (
    <Stack gap={2}>
      <Button variant="primary" loading={outcome === "opening"} onClick={click}>
        Ver el proyecto
      </Button>
      <div role="status">{message !== undefined && <Text tone="muted">{message}</Text>}</div>
    </Stack>
  );
}
