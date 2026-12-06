import { Badge, Card, Eyebrow, Heading, Stack, Text } from "@hif/web/ui";

/** The map with every project, one screen away (HIF-131). */
const MAP = "?screen=mapa";

/** The neighbour's home: the featured case and the way to the projects near them. */
export function Home() {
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
      <Card
        title="Línea de transmisión Kimal – Lo Aguirre"
        description="Una línea de alta tensión que cruza cinco regiones, de Antofagasta a la Metropolitana."
        actions={<Badge tone="brand">Caso destacado</Badge>}
      />
      <Card title="Proyectos cerca de ti" description="Búscalos en el mapa por comuna o región.">
        <a href={MAP}>Ver proyectos en el mapa</a>
      </Card>
    </Stack>
  );
}
