import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  Heading,
  Notice,
  Stack,
  Text,
  useToast,
} from "@hif/web/ui";
import { useState, type ReactNode } from "react";

import { useTakeMove, type Case } from "./data";
import { IcsaraSummary } from "./icsara/Summary";
import { eventLabel, guardLabel, stateLabel } from "./labels";
import { primaryMove } from "./nextMove";

type Move = Case["enabled"][number];

interface Props {
  current: Case;
  expedienteUrl?: string | null;
  /** Opens the ICSARA tab, where the Adenda is answered and filed with its PDF. */
  onAnswer: () => void;
}

const INSTRUMENT_GUARDS: readonly string[] = ["is_dia", "is_eia"];

/** A move that needs the other instrument (publish_extract on a DIA) never applies (correction c). */
function wrongInstrument(move: Move, facts: readonly string[]): boolean {
  const known = facts.some((f) => INSTRUMENT_GUARDS.includes(f));
  return known && move.missing_guards.some((g) => INSTRUMENT_GUARDS.includes(g));
}

/** What the confirmation says the move does to the case. */
function effect(move: Move, current: Case): string {
  if (move.event === "withdraw") return "El caso terminará aquí y no podrás retomarlo.";
  if (move.to_state === current.state)
    return "Quedará registrado en el expediente con fecha de hoy. La etapa no cambia.";
  return `Quedará registrado en el expediente con fecha de hoy. El caso pasará a: ${stateLabel(move.to_state)}.`;
}

/**
 * "Ahora te toca" (titular.md 2.2): what the kernel offers the titular now, each move with its
 * legal source, confirmed before it is taken; the ICSARA's progress; and the Adenda, which is
 * filed with its PDF. Four headings, as every role's panel (critique 1).
 */
/** The titular's moves in the panel's groups; wrong-instrument moves are dropped. */
function groupMoves(current: Case) {
  const offered = current.enabled.filter((m) => !wrongInstrument(m, current.facts));
  const primary = primaryMove(offered);
  const ready = (m: Move) => m.missing_guards.length === 0;
  const ordinary = offered.filter((m) => m.event !== "withdraw");
  return {
    primary,
    other: ordinary.filter((m) => m !== primary && ready(m)),
    blocked: ordinary.filter((m) => !ready(m)),
    withdraw: offered.find((m) => m.event === "withdraw" && ready(m)),
  };
}

/** Takes a move and says how it went in a toast: done, refused with its source, or failed. */
function useTakeWithToast(caseId: number) {
  const take = useTakeMove(caseId);
  const toast = useToast();
  const run = (move: Move, done: () => void) => {
    take.mutate(move.event, {
      onSuccess: (outcome) => {
        done();
        if (outcome.ok) {
          toast({
            tone: "success",
            title: `Listo: ${eventLabel(move.event)}`,
            body: `El caso está en: ${stateLabel(outcome.case.state)}.`,
          });
          return;
        }
        const source = outcome.rejected.legal_source;
        toast({
          tone: "error",
          title: "El procedimiento no permite este paso",
          body: `${outcome.rejected.reason}.${source ? ` Fuente: ${source}.` : ""}`,
        });
      },
      onError: () => {
        done();
        toast({
          tone: "error",
          title: "No se pudo registrar el paso",
          body: "Puedes reintentar: no se registrará dos veces.",
        });
      },
    });
  };
  return { run, pending: take.isPending };
}

/**
 * "Ahora te toca" (titular.md 2.2): what the kernel offers the titular now, each move with its
 * legal source, confirmed before it is taken; the ICSARA's progress; and the Adenda, which is
 * filed with its PDF. Four headings, as every role's panel (critique 1).
 */
export function NowTab({ current, expedienteUrl = null, onAnswer }: Props) {
  const take = useTakeWithToast(current.id);
  const [asking, setAsking] = useState<Move | null>(null);
  const summary = (
    <IcsaraSummary current={current} expedienteUrl={expedienteUrl} onAnswer={onAnswer} />
  );

  if (current.mode === "replay") {
    return (
      <Stack gap={4}>
        <Notice tone="info" title="En el expediente real no se toman pasos">
          Es la historia tal como ocurrió. Para actuar, abre una simulación de este proyecto.
        </Notice>
        {summary}
      </Stack>
    );
  }

  const { primary, other, blocked, withdraw } = groupMoves(current);
  const close = () => {
    setAsking(null);
  };

  const button = (move: Move, danger = false) => (
    <Button
      variant={danger ? "danger" : "primary"}
      size="sm"
      disabled={take.pending}
      onClick={() => {
        setAsking(move);
      }}
    >
      {eventLabel(move.event)}
    </Button>
  );

  return (
    <Stack gap={6}>
      <Stack gap={3}>
        <Heading level={2}>Ahora te toca</Heading>
        {primary === undefined ? (
          <Text tone="muted">
            Ahora no te toca actuar. El caso espera al SEA. Te avisaremos cuando cambie.
          </Text>
        ) : primary.event === "file_adenda" ? (
          <MoveCard move={primary} current={current}>
            Responde las preguntas del SEA y presenta la Adenda con su PDF.
          </MoveCard>
        ) : (
          <MoveCard move={primary} current={current} action={button(primary)} />
        )}
        {summary}
      </Stack>
      {other.length > 0 && (
        <Stack gap={3}>
          <Heading level={2}>Otras acciones</Heading>
          {other.map((m) => (
            <MoveCard key={m.event} move={m} current={current} action={button(m)} />
          ))}
        </Stack>
      )}
      {blocked.length > 0 && (
        <details className="titular-later">
          <summary>Aún no disponibles ({blocked.length})</summary>
          <Stack gap={2}>
            {blocked.map((m) => (
              <MoveCard key={m.event} move={m} current={current}>
                Aún no puedes: falta {m.missing_guards.map(guardLabel).join(", ")}.
              </MoveCard>
            ))}
          </Stack>
        </details>
      )}
      {withdraw && (
        <details className="titular-later">
          <summary>Más opciones</summary>
          <MoveCard move={withdraw} current={current} action={button(withdraw, true)} />
        </details>
      )}
      {asking !== null && (
        <MoveConfirm
          move={asking}
          current={current}
          pending={take.pending}
          onConfirm={() => {
            take.run(asking, close);
          }}
          onCancel={close}
        />
      )}
    </Stack>
  );
}

function MoveConfirm({
  move,
  current,
  pending,
  onConfirm,
  onCancel,
}: {
  move: Move;
  current: Case;
  pending: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const final = move.event === "withdraw";
  return (
    <ConfirmDialog
      open
      title={`¿${eventLabel(move.event)}?`}
      tone={final ? "danger" : "default"}
      confirmLabel={final ? eventLabel(move.event) : "Sí, registrar"}
      pending={pending}
      onConfirm={onConfirm}
      onCancel={onCancel}
    >
      <p>
        {effect(move, current)} Fundamento: {move.legal_source}.
      </p>
    </ConfirmDialog>
  );
}

function MoveCard({
  move,
  current,
  action,
  children,
}: {
  move: Move;
  current: Case;
  action?: ReactNode;
  children?: ReactNode;
}) {
  const same = move.to_state === current.state;
  return (
    <Card
      title={eventLabel(move.event)}
      description={
        same
          ? "Queda registrado. La etapa no cambia."
          : `El caso pasa a: ${stateLabel(move.to_state)}`
      }
      actions={
        <Stack direction="row" gap={2} align="center">
          <Badge tone="neutral">{move.legal_source}</Badge>
          {action}
        </Stack>
      }
    >
      {children && <Text size="sm">{children}</Text>}
    </Card>
  );
}
