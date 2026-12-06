import { QueryView } from "@hif/web/query";
import { Badge, Button, Notice, Stack, Table, Text, type Column, type Tone } from "@hif/web/ui";
import { useState } from "react";

import { fileSize } from "./format";
import { PdfPicker } from "./PdfPicker";
import { useDocuments, useUploadDocument, type CaseDocument } from "./data";

const when = (iso: string) =>
  new Date(iso).toLocaleString("es-CL", { dateStyle: "medium", timeStyle: "short" });

const PARSE: Record<string, { label: string; tone: Tone }> = {
  not_queued: { label: "Por leer", tone: "neutral" },
  queued: { label: "En cola", tone: "info" },
  running: { label: "Leyendo", tone: "info" },
  ok: { label: "Leído", tone: "success" },
  partial: { label: "Leído en parte", tone: "warning" },
  failed: { label: "No se pudo leer", tone: "danger" },
  unsupported: { label: "Formato no legible", tone: "danger" },
  too_large: { label: "Demasiado grande", tone: "danger" },
  encrypted: { label: "Protegido", tone: "danger" },
};

/** How far the text reading (docparse) got with the file, with its page count once known. */
function ParseBadge({ document }: { document: CaseDocument }) {
  const parse = PARSE[document.parse_status] ?? { label: document.parse_status, tone: "neutral" };
  const pages = document.page_count === null ? "" : ` · ${String(document.page_count)} págs.`;
  return (
    <Badge tone={parse.tone} dot={document.parse_status === "running" ? "pulse" : true}>
      {parse.label}
      {pages}
    </Badge>
  );
}

const COLUMNS: Column<CaseDocument>[] = [
  { key: "name", header: "Archivo", render: (d) => d.name },
  {
    key: "kind",
    header: "Tipo",
    render: (d) => (d.kind === "adenda" ? <Badge tone="brand">Adenda</Badge> : <Badge>Otro</Badge>),
  },
  { key: "bytes", header: "Tamaño", align: "end", render: (d) => fileSize(d.bytes) },
  { key: "uploaded", header: "Subido", render: (d) => when(d.uploaded_at) },
  { key: "parse", header: "Lectura", render: (d) => <ParseBadge document={d} /> },
];

/** The case's uploaded documents, and a form to upload one more PDF. */
export function Documents({ caseId }: { caseId: number }) {
  const documents = useDocuments(caseId);
  const upload = useUploadDocument(caseId);
  const [file, setFile] = useState<File | null>(null);

  return (
    <Stack gap={6}>
      <Stack gap={3}>
        <PdfPicker label="Subir un PDF al caso" file={file} onChange={setFile} />
        <Stack direction="row" gap={3} align="center">
          <Button
            variant="primary"
            disabled={file === null}
            loading={upload.isPending}
            onClick={() => {
              if (file === null) return;
              upload.mutate(
                { file, kind: "other" },
                {
                  onSuccess: () => {
                    setFile(null);
                  },
                }
              );
            }}
          >
            Subir documento
          </Button>
          <Text tone="muted">Subir un documento no cambia el estado del caso.</Text>
        </Stack>
        {upload.status === "error" && (
          <Notice tone="danger" title="No se pudo subir el documento">
            <p>{upload.error.message}</p>
          </Notice>
        )}
        {upload.status === "success" && (
          <Notice tone="success" title="Documento subido">
            <p>{upload.data.name}</p>
          </Notice>
        )}
      </Stack>
      <QueryView
        query={documents}
        isEmpty={(rows) => rows.length === 0}
        errorTitle="No se pudieron cargar los documentos"
        empty={<Text tone="muted">Aún no has subido documentos a este caso.</Text>}
      >
        {(rows) => (
          <Table
            caption="Documentos del caso"
            columns={COLUMNS}
            rows={rows}
            rowKey={(d) => String(d.id)}
          />
        )}
      </QueryView>
    </Stack>
  );
}
