import { QueryView } from "@hif/web/query";
import { Badge, Heading, Panel, SplitView, Stack, Table, Text, type Column } from "@hif/web/ui";
import { useState } from "react";

import {
  LIMIT,
  RADIUS_M,
  START,
  useProject,
  useProjectsNear,
  type NearbyProject,
  type Point,
} from "./data";
import { ProjectMap } from "./ProjectMap";

const km = (metres: number) => `${(metres / 1000).toFixed(1)} km`;

const COLUMNS: Column<NearbyProject>[] = [
  { key: "name", header: "Proyecto", render: (p) => p.name },
  { key: "instrument", header: "Instrumento", render: (p) => p.expediente.instrument ?? "—" },
  { key: "status", header: "Estado", render: (p) => p.expediente.listing_status ?? "—" },
  { key: "distance", header: "Distancia", align: "end", render: (p) => km(p.distance_m) },
];

/** SEIA projects near the map's centre, from the database; a click shows one in a panel. */
export function ProyectosScreen() {
  const [centre, setCentre] = useState<Point>(START);
  const [selected, setSelected] = useState<number | null>(null);
  const near = useProjectsNear(centre);
  const close = () => {
    setSelected(null);
  };

  return (
    <SplitView panel={selected === null ? null : <ProjectPanel id={selected} onClose={close} />}>
      <Stack gap={6}>
        <Stack gap={2}>
          <Heading level={1}>Proyectos</Heading>
          <Text tone="muted">
            Proyectos del SEIA a menos de {km(RADIUS_M)} del centro del mapa, del más cercano al más
            lejano (hasta {LIMIT}). Mueve el mapa para buscar en otra zona.
          </Text>
        </Stack>
        <ProjectMap
          start={START}
          projects={near.data ?? []}
          onSelect={setSelected}
          onMove={setCentre}
        />
        <QueryView
          query={near}
          isEmpty={(rows) => rows.length === 0}
          errorTitle="No se pudieron cargar los proyectos"
        >
          {(rows) => (
            <Table
              caption="Proyectos cercanos"
              columns={COLUMNS}
              rows={rows}
              rowKey={(p) => String(p.id)}
              onRowClick={(p) => {
                setSelected(p.id);
              }}
            />
          )}
        </QueryView>
      </Stack>
    </SplitView>
  );
}

function ProjectPanel({ id, onClose }: { id: number; onClose: () => void }) {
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
