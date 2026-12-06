import { QueryView } from "@hif/web/query";
import { Badge, Button, Card, EmptyState, Eyebrow, Heading, Stack, Text } from "@hif/web/ui";

import { useFeatured } from "./data";

/** The map with every project, one screen away (HIF-131). */
const MAP = "?screen=mapa";

/** The neighbour's home: the featured case and the way to the projects near them. */
export function Home({ onOpen }: { onOpen: (caseId: number) => void }) {
  const featured = useFeatured();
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
        {(f) =>
          f !== null && (
            <Card
              title={f.projectName}
              description="Una línea de alta tensión que cruza cinco regiones, de Antofagasta a la Metropolitana. En esta simulación su participación ciudadana está abierta: puedes enviar una observación."
              actions={
                <Stack direction="row" gap={2}>
                  <Badge tone="warning">Simulación</Badge>
                  <Badge tone="brand">Caso destacado</Badge>
                </Stack>
              }
            >
              <div>
                <Button
                  variant="primary"
                  onClick={() => {
                    onOpen(f.caseId);
                  }}
                >
                  Ver el proyecto
                </Button>
              </div>
            </Card>
          )
        }
      </QueryView>
      <Card title="Proyectos cerca de ti" description="Búscalos en el mapa por comuna o región.">
        <a href={MAP}>Ver proyectos en el mapa</a>
      </Card>
    </Stack>
  );
}
