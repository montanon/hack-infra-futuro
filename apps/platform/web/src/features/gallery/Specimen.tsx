import {
  Badge,
  Button,
  Card,
  EmptyState,
  Eyebrow,
  Grid,
  Heading,
  Notice,
  Panel,
  Select,
  Skeleton,
  Spinner,
  Stack,
  Stat,
  Table,
  Tabs,
  Text,
  TextInput,
} from "@hif/web/ui";

interface Row {
  id: string;
  name: string;
  region: string;
  mw: number;
}

const ROWS: Row[] = [
  { id: "1", name: "Parque Solar Atacama Norte", region: "Antofagasta", mw: 220 },
  { id: "2", name: "Línea de Transmisión Sur", region: "Biobío", mw: 1500 },
  { id: "3", name: "Planta Desaladora Costa", region: "Coquimbo", mw: 35 },
];

const COLUMNS = [
  { key: "name", header: "Proyecto", render: (r: Row) => r.name },
  { key: "region", header: "Región", render: (r: Row) => r.region },
  { key: "mw", header: "MW", align: "end" as const, render: (r: Row) => r.mw },
];

// Every component of @hif/web/ui with sample content. The content is illustrative, not data.
export function Specimen() {
  return (
    <Stack gap={8}>
      <Stack gap={2}>
        <Eyebrow>Tipografía</Eyebrow>
        <Heading level={1} size="display">
          Titular de pantalla
        </Heading>
        <Heading level={2}>Título de sección</Heading>
        <Text tone="muted">Texto secundario para contexto y ayudas.</Text>
      </Stack>

      <Grid min="var(--size-grid-min)">
        <Stat label="Proyectos" value="1.284" hint="muestra" />
        <Stat label="En evaluación" value="312" tone="warning" />
        <Stat label="Aprobados" value="851" tone="success" />
      </Grid>

      <Stack direction="row" gap={2} align="center">
        <Button variant="primary">Primario</Button>
        <Button variant="secondary">Secundario</Button>
        <Button variant="ghost">Fantasma</Button>
        <Button variant="danger">Peligro</Button>
        <Button variant="primary" loading>
          Cargando
        </Button>
        <Spinner />
      </Stack>

      <Stack direction="row" gap={2}>
        <Badge>Neutral</Badge>
        <Badge tone="brand">Marca</Badge>
        <Badge tone="info" dot>
          Info
        </Badge>
        <Badge tone="success" dot="pulse">
          En vivo
        </Badge>
        <Badge tone="warning">Aviso</Badge>
        <Badge tone="danger">Rechazado</Badge>
      </Stack>

      <Stack gap={3}>
        <Notice title="Información">Un aviso informativo.</Notice>
        <Notice tone="success" title="Listo">
          La operación terminó.
        </Notice>
        <Notice tone="warning" title="Atención">
          Revisa antes de seguir.
        </Notice>
        <Notice tone="danger" title="Error">
          No se pudo completar.
        </Notice>
      </Stack>

      <Grid min="var(--size-grid-min)">
        <Card title="Tarjeta" description="Superficie sólida" actions={<Badge>Nuevo</Badge>}>
          <Text>Contenido de la tarjeta.</Text>
        </Card>
        <Card title="Interactiva" description="Se eleva al pasar" interactive>
          <Text>Abre algo.</Text>
        </Card>
        <Card title="Vidrio" variant="glass">
          <Skeleton lines={3} />
        </Card>
      </Grid>

      <Tabs
        label="Ejemplo de pestañas"
        tabs={[
          { id: "a", label: "Resumen", content: <Text>Primera pestaña.</Text> },
          { id: "b", label: "Etapas", content: <Text>Segunda pestaña.</Text> },
          { id: "c", label: "Documentos", content: <Text>Tercera pestaña.</Text> },
        ]}
      />

      <Table caption="Tabla" columns={COLUMNS} rows={ROWS} rowKey={(r) => r.id} />

      <Grid min="var(--size-grid-min)">
        <TextInput label="Campo de texto" placeholder="Escribe aquí" hint="Una ayuda breve" />
        <TextInput label="Con error" defaultValue="valor" error="Este valor no sirve" />
        <Select
          label="Selector"
          defaultValue="dia"
          options={[
            { value: "dia", label: "DIA" },
            { value: "eia", label: "EIA" },
          ]}
        />
      </Grid>

      <Panel title="Panel lateral" footer={<Button size="sm">Acción</Button>}>
        <Text>El panel va al costado de una pantalla, con el registro elegido.</Text>
      </Panel>

      <EmptyState
        title="Estado vacío"
        description="Lo que se ve cuando aún no hay datos."
        action={<Button variant="secondary">Crear</Button>}
      />
    </Stack>
  );
}
