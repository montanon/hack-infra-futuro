import { QueryView } from "@hif/web/query";
import { EmptyState, Heading, Stack, Text } from "@hif/web/ui";
import { useState } from "react";

import { CaseList, type CaseRow } from "./CaseList";
import { CaseView } from "./CaseView";
import { useMyCases } from "./data";

/** The project owner's screen: the cases waiting on them, and one case to act on (HIF-142). */
export function TitularScreen() {
  const [open, setOpen] = useState<CaseRow | null>(null);
  const cases = useMyCases();

  if (open !== null) {
    return (
      <CaseView
        caseId={open.id}
        title={open.project}
        onBack={() => {
          setOpen(null);
        }}
      />
    );
  }
  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>Mis proyectos</Heading>
        <Text tone="muted">
          Tus casos en el SEIA que esperan algo de ti, con su estado y el próximo plazo. Abre uno
          para ver qué puedes hacer ahora, responder un ICSARA o subir documentos.
        </Text>
      </Stack>
      <QueryView
        query={cases}
        isEmpty={(rows) => rows.length === 0}
        empty={
          <EmptyState
            title="Ningún caso espera algo de ti"
            description="Cuando el SEA te pida algo, el caso aparecerá aquí."
          />
        }
        errorTitle="No se pudieron cargar tus proyectos"
      >
        {(rows) => <CaseList rows={rows} onOpen={setOpen} />}
      </QueryView>
    </Stack>
  );
}
