import { Card, EmptyState, Eyebrow, Grid, Heading, Stack, Text } from "@hif/web/ui";

// Titulares de proyectos: where a titular will upload a project draft (documents and location)
// and get similar projects, what to consider and a checklist (Linear J1). Not built yet.

const STEPS = [
  { title: "1. Sube tu borrador", text: "Los documentos del proyecto y dónde se ubica." },
  { title: "2. Mira proyectos similares", text: "Qué se les preguntó a proyectos parecidos." },
  { title: "3. Recibe tu lista", text: "Lo que deberás considerar y completar antes de ingresar." },
];

export function ProponentsScreen() {
  return (
    <Stack gap={8}>
      <Stack gap={3}>
        <Eyebrow>Titulares de proyectos</Eyebrow>
        <Heading level={1} size="xl">
          Prepara tu proyecto <em>antes de ingresarlo</em>
        </Heading>
        <Text size="lg" prose>
          Llega a la evaluación ambiental sabiendo qué te van a pedir.
        </Text>
      </Stack>
      <Grid min="var(--size-grid-min)" gap={4}>
        {STEPS.map((s) => (
          <Card key={s.title} title={s.title}>
            <Text>{s.text}</Text>
          </Card>
        ))}
      </Grid>
      <EmptyState
        title="Esta vista está en construcción"
        description="Aquí podrás subir el borrador de tu proyecto con tu cuenta."
      />
    </Stack>
  );
}
