import { QueryView } from "@hif/web/query";
import { Badge, Panel, Stack, Text } from "@hif/web/ui";

import { useProject } from "./data";

/** One project with its expedientes, comunas and regions, from GET /api/projects/{id}. */
export function ProjectPanel({ id, onClose }: { id: number; onClose: () => void }) {
  const project = useProject(id);
  return (
    <Panel title={project.data?.name ?? "Proyecto"} onClose={onClose}>
      <QueryView query={project} errorTitle="No se pudo cargar el proyecto">
        {(p) => (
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
          </Stack>
        )}
      </QueryView>
    </Panel>
  );
}
