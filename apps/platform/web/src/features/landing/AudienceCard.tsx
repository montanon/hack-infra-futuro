import { Badge, Card, Stack, Text } from "@hif/web/ui";
import type { ReactNode } from "react";

import type { Audience } from "./audiences";

interface Props {
  audience: Audience;
  /** Replaces the card's title: the sign-in page names the role ("Vecino") instead of the party. */
  title?: string;
  /** Replaces the card's points: the sign-in page puts its actions there. */
  children?: ReactNode;
}

/** One party of the triad: who they are, when they come in and what they get here. */
export function AudienceCard({ audience: a, title, children }: Props) {
  return (
    <Card
      id={a.id}
      className="landing-audience"
      title={title ?? a.name}
      description={a.role}
      actions={<Badge tone="brand">{a.number}</Badge>}
    >
      <Stack gap={3}>
        <p className="landing-audience__moment">{a.moment}</p>
        <Text>{a.summary}</Text>
        {children ?? (
          <ul className="landing-audience__points">
            {a.points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        )}
      </Stack>
    </Card>
  );
}
