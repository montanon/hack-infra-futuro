import { QueryView } from "@hif/web/query";
import { Badge, Button, Heading, Stack, Tabs, Text } from "@hif/web/ui";

import { Moves, Timeline } from "./CaseParts";
import { Documents } from "./Documents";
import { IcsaraAnswer } from "./IcsaraAnswer";
import { useCase } from "./data";
import { stateLabel } from "./labels";
import "./titular.css";

interface Props {
  caseId: number;
  /** The project's name, from the list the case was opened from. */
  title: string;
  onBack: () => void;
}

/** One case as its titular sees it: where it is, what they may do now, its history and documents. */
export function CaseView({ caseId, title, onBack }: Props) {
  const found = useCase(caseId);
  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <div>
          <Button variant="ghost" size="sm" onClick={onBack}>
            ← Mis proyectos
          </Button>
        </div>
        <Heading level={1}>{title}</Heading>
      </Stack>
      <QueryView query={found} errorTitle="No se pudo cargar el caso">
        {(c) => {
          const filing = c.enabled.find((move) => move.event === "file_adenda");
          return (
            <Stack gap={6}>
              <Stack direction="row" gap={2} align="center">
                <Text tone="muted">Estado:</Text>
                <Badge tone={filing ? "warning" : "info"} dot={filing ? "pulse" : true}>
                  {stateLabel(c.state)}
                </Badge>
                {c.mode === "simulation" && <Badge tone="warning">Simulación</Badge>}
              </Stack>
              <Tabs
                label="Secciones del caso"
                tabs={[
                  {
                    id: "ahora",
                    label: "Qué hacer ahora",
                    content: (
                      <Stack gap={6}>
                        <Moves caseId={caseId} moves={c.enabled} />
                        <Heading level={2}>Historia del caso</Heading>
                        <Timeline steps={c.history} />
                      </Stack>
                    ),
                  },
                  {
                    id: "icsara",
                    label: "Responder ICSARA",
                    content: <IcsaraAnswer caseId={caseId} filing={filing} />,
                  },
                  { id: "documentos", label: "Documentos", content: <Documents caseId={caseId} /> },
                ]}
              />
            </Stack>
          );
        }}
      </QueryView>
    </Stack>
  );
}
