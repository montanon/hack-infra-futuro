import { Card, EmptyState, Eyebrow, Grid, Heading, Stack, Text } from "@hif/web/ui";

// Ciudadanos: where a citizen will write an observación ciudadana (HIF-44, not built yet). Until
// then it explains what an observation is. Facts from the corpus, .agents/skills/corpus/seia/
// participation.md (Ley 19.300 arts. 20, 29, 30 bis; confidence official, verified 2026-12-05).

const FACTS = [
  {
    title: "Qué es",
    text: "Un comentario de cualquier persona u organización sobre un proyecto en evaluación, dentro del periodo de Participación Ciudadana (PAC) que abre el SEA.",
  },
  {
    title: "Cuándo se puede",
    text: "En un EIA, siempre: 60 días hábiles. En una DIA, solo si el proyecto genera cargas ambientales y lo piden 2 organizaciones o 10 personas afectadas: 20 días hábiles.",
  },
  {
    title: "Qué pasa después",
    text: "La autoridad responde cada observación en la resolución final (RCA). Si no fue considerada, quien la hizo puede reclamar.",
  },
];

export function ObservationsScreen() {
  return (
    <Stack gap={8}>
      <Stack gap={3}>
        <Eyebrow>Ciudadanos</Eyebrow>
        <Heading level={1} size="xl">
          Observaciones <em>ciudadanas</em>
        </Heading>
        <Text size="lg" prose>
          Opina sobre los proyectos que se evalúan en tu territorio, con base técnica y dentro del
          plazo.
        </Text>
      </Stack>
      <Grid min="var(--size-grid-min)" gap={4}>
        {FACTS.map((f) => (
          <Card key={f.title} title={f.title}>
            <Text>{f.text}</Text>
          </Card>
        ))}
      </Grid>
      <EmptyState
        title="Esta vista está en construcción"
        description="Aquí podrás elegir un proyecto con participación abierta y escribir tu observación."
      />
    </Stack>
  );
}
