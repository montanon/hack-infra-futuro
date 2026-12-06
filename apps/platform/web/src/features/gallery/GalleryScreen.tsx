import { Grid, Heading, Stack, Text } from "@hif/web/ui";

import { Specimen } from "./Specimen";

// The component kit in both themes, to build screens from (development builds only, HIF-84).
export function GalleryScreen() {
  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>Galería de componentes</Heading>
        <Text tone="muted">
          Todo lo que ofrece <code>@hif/web/ui</code>, en tema claro y oscuro.
        </Text>
      </Stack>
      <Grid min="var(--size-panel)" gap={6}>
        <section className="hif-themed" data-theme="light" aria-label="Tema claro">
          <Specimen />
        </section>
        <section className="hif-themed" data-theme="dark" aria-label="Tema oscuro">
          <Specimen />
        </section>
      </Grid>
    </Stack>
  );
}
