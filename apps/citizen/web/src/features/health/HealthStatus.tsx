import { QueryView } from "@hif/web/query";
import { Badge, Card, Skeleton, Stack } from "@hif/web/ui";

import type { Health } from "@/api/client";

import { useHealth } from "./data";

function Status({ health }: { health: Health }) {
  const up = (value: string) => value === "ok";
  return (
    <Stack direction="row" gap={2}>
      <Badge tone={up(health.status) ? "success" : "danger"} dot="pulse">
        API {health.status}
      </Badge>
      <Badge tone={up(health.database) ? "success" : "danger"} dot>
        Database {health.database}
      </Badge>
    </Stack>
  );
}

// Shows whether this app's API, and the database behind it, can be reached.
export function HealthStatus() {
  const query = useHealth();
  return (
    <Card title="System status" description="Checked every 30 seconds." variant="glass">
      <QueryView
        query={query}
        loading={<Skeleton lines={1} label="Checking the API" />}
        errorTitle="The API cannot be reached"
      >
        {(health) => <Status health={health} />}
      </QueryView>
    </Card>
  );
}
