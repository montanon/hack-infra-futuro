import type { ReactNode } from "react";

import { QueryView } from "@hif/web/query";
import { Badge, Button, Card, EmptyState, Eyebrow, Heading, Stack, Text } from "@hif/web/ui";

import { type Featured, useFeatured } from "./data";
import { MAP } from "./summary";

/**
 * The neighbour's home: the featured case (Kimal), then the app's workspace of projects when it
 * gives one, else the way to the projects near them on the map.
 */
export function Home({
  onOpen,
  workspace,
}: {
  onOpen: (caseId: number) => void;
  workspace?: ReactNode;
}) {
  const featured = useFeatured();
  if (workspace !== undefined) {
    return (
      <Stack gap={6}>
        <QueryView query={featured} loading={null} isEmpty={(f) => f === null} empty={null}>
          {(f) => f !== null && <FeaturedCard featured={f} onOpen={onOpen} compact />}
        </QueryView>
        {workspace}
      </Stack>
    );
  }
  return (
    <Stack gap={8}>
      <Stack gap={2}>
        <Eyebrow>Vecino</Eyebrow>
        <Heading level={1}>Proyectos que te afectan</Heading>
        <Text tone="muted" prose>
          Revisa en qué etapa está un proyecto cerca de ti, qué ha pasado y cuándo puedes enviar
          observaciones.
        </Text>
      </Stack>
      <QueryView
        query={featured}
        isEmpty={(f) => f === null}
        empty={
          <EmptyState
            title="Aún no hay un caso destacado"
            description="Cuando se cargue el caso Kimal – Lo Aguirre, aparecerá aquí."
          />
        }
        errorTitle="No se pudo cargar el caso destacado"
      >
        {(f) => f !== null && <FeaturedCard featured={f} onOpen={onOpen} />}
      </QueryView>
      <Card title="Proyectos cerca de ti" description="Búscalos en el mapa por comuna o región.">
        <a href={MAP}>Ver proyectos en el mapa</a>
      </Card>
    </Stack>
  );
}

function FeaturedCard({
  featured: f,
  onOpen,
  compact = false,
}: {
  featured: Featured;
  onOpen: (caseId: number) => void;
  compact?: boolean;
}) {
  return (
    <Card
      title={f.projectName}
      description={
        compact
          ? undefined
          : "Una línea de alta tensión que cruza cinco regiones, de Antofagasta a la Metropolitana. Mira en qué etapa está y cuándo puedes participar."
      }
      actions={
        <Stack direction="row" gap={2}>
          {f.mode === "simulation" && <Badge tone="warning">Simulación</Badge>}
          <Badge tone="brand">Caso destacado</Badge>
        </Stack>
      }
    >
      <div>
        <Button
          variant={compact ? "secondary" : "primary"}
          onClick={() => {
            onOpen(f.caseId);
          }}
        >
          Ver el proyecto
        </Button>
      </div>
    </Card>
  );
}
