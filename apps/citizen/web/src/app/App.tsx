import { QueryProvider } from "@hif/web/query";
import { Eyebrow, Heading, Page, Stack, Text } from "@hif/web/ui";

import { HealthStatus } from "@/features/health";

// The app's frame: providers and layout. It composes features; it never fetches (ADR-0021).
export function App() {
  return (
    <QueryProvider>
      <Page>
        <Stack gap={12}>
          <Stack gap={4}>
            <Eyebrow>Hack Infra Futuro</Eyebrow>
            <Heading level={1} size="display">
              Citizen platform
            </Heading>
            <Text tone="muted" size="lg" prose>
              Follow the environmental assessment of the projects near you, from the first filing to
              the final decision.
            </Text>
          </Stack>
          <HealthStatus />
        </Stack>
      </Page>
    </QueryProvider>
  );
}
