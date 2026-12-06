import { QueryView } from "@hif/web/query";
import { EmptyState, Heading, Stack, Text } from "@hif/web/ui";
import { useCaseInAddress } from "./address";
import { CaseList } from "./CaseList";
import { CaseView } from "./CaseView";
import { useMyCases } from "./data";

/** The project owner's screen: the cases waiting on them, and one case to act on (HIF-142). */
export function TitularScreen() {
  const { caseId, open } = useCaseInAddress();
  const cases = useMyCases();

  if (caseId !== null) {
    // After a reload the list may still be loading: the case number stands in for the name.
    const row = cases.data?.find((r) => r.id === caseId);
    return (
      <CaseView
        key={caseId}
        caseId={caseId}
        title={row?.project ?? `Caso ${String(caseId)}`}
        onBack={() => {
          open(null);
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
        {(rows) => (
          <CaseList
            rows={rows}
            onOpen={(row) => {
              open(row.id);
            }}
          />
        )}
      </QueryView>
    </Stack>
  );
}
