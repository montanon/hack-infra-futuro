import { Button, Card, ConfirmDialog, EmptyState, Stack, Text, useToast } from "@hif/web/ui";
import { useId, useState } from "react";

import { useTakeMove, type Case, type CaseActor, type Move } from "./data";
import { stateLabel } from "./labels";
import { moveGroups, type GroupedMove, type MoveGroup } from "./moveGroups";

interface Props {
  /** The case as this actor sees it: its stage, mode and the moves the kernel offers. */
  current: Pick<Case, "id" | "state" | "mode" | "facts" | "enabled">;
  actor: CaseActor;
}

/** Moves that end or undo a case on the ordinary path: asked in danger tone. */
const DANGER_EVENTS: ReadonlySet<Move["event"]> = new Set([
  "qualify_unfavourably",
  "withdraw",
  "declare_inadmissible",
  "terminate_early",
]);

const isDanger = (g: GroupedMove, group: MoveGroup["key"]) =>
  group === "more" || DANGER_EVENTS.has(g.move.event);

/**
 * What the evaluador may decide on a case now, grouped (moveGroups): the next step first, then the
 * other actions, then what is still blocked and why, and the exceptional moves collapsed. Each
 * step is asked in a dialog with its consequence and legal source; the answer comes as a toast.
 */
export function DecisionPanel({ current, actor }: Props) {
  if (current.mode === "replay") {
    return (
      <Card title="Qué puedes hacer ahora">
        <Text tone="muted">Expediente real: solo lectura</Text>
      </Card>
    );
  }
  return <Decisions current={current} actor={actor} />;
}

function Decisions({ current, actor }: Props) {
  const take = useTakeMove(current.id, actor);
  const toast = useToast();
  const [asking, setAsking] = useState<{ item: GroupedMove; danger: boolean } | null>(null);
  const groups = moveGroups(current);
  const offered = groups.some((g) => g.moves.length > 0);

  const confirm = () => {
    if (asking === null) return;
    const { item } = asking;
    take.mutate(item.move.event, {
      onSuccess: (outcome) => {
        setAsking(null);
        if (outcome.ok) {
          toast({ tone: "success", title: `Listo: ${item.label}. ${item.move.legal_source}` });
        } else {
          const source = outcome.rejected.legal_source ?? "ninguna regla permite este paso aquí";
          toast({
            tone: "error",
            title: `El procedimiento no permite este paso: ${outcome.rejected.reason}. Fuente: ${source}.`,
          });
        }
      },
      onError: () => {
        setAsking(null);
        toast({
          tone: "error",
          title: "No se pudo enviar el paso",
          body: "Revisa tu conexión y vuelve a intentarlo: el reintento no repite el paso.",
        });
      },
    });
  };

  return (
    <Card title="Qué puedes hacer ahora">
      {offered ? (
        <Stack gap={5}>
          {groups.map((group) =>
            group.moves.length === 0 ? null : (
              <GroupSection
                key={group.key}
                group={group}
                state={current.state}
                onAsk={(item) => {
                  setAsking({ item, danger: isDanger(item, group.key) });
                }}
              />
            )
          )}
        </Stack>
      ) : (
        <EmptyState title="Ahora no te toca en esta etapa" />
      )}
      {asking !== null && (
        <ConfirmDialog
          open
          title={`¿${asking.item.label}?`}
          confirmLabel={asking.item.label}
          tone={asking.danger ? "danger" : "default"}
          pending={take.isPending}
          onConfirm={confirm}
          onCancel={() => {
            setAsking(null);
          }}
        >
          <p>
            {asking.item.move.to_state === current.state
              ? `La etapa del caso no cambia: sigue en «${stateLabel(current.state)}».`
              : `El caso pasará de «${stateLabel(current.state)}» a «${stateLabel(asking.item.move.to_state)}».`}
          </p>
          <p>Fundamento: {asking.item.move.legal_source}</p>
          {current.mode === "simulation" ? (
            <p>Esto es una simulación: el expediente real no cambia.</p>
          ) : (
            <p>Este paso queda en el expediente y no se puede deshacer.</p>
          )}
        </ConfirmDialog>
      )}
    </Card>
  );
}

interface GroupProps {
  group: MoveGroup;
  state: Case["state"];
  onAsk: (item: GroupedMove) => void;
}

function GroupSection({ group, state, onAsk }: GroupProps) {
  const id = useId();
  const [open, setOpen] = useState(!group.collapsed);
  const blocked = group.key === "blocked";
  return (
    <section aria-labelledby={`${id}-heading`}>
      <Stack gap={3}>
        {group.collapsed ? (
          <h4 id={`${id}-heading`} className="hif-heading" data-size="md">
            <Button
              variant="ghost"
              size="sm"
              aria-expanded={open}
              aria-controls={`${id}-moves`}
              onClick={() => {
                setOpen((was) => !was);
              }}
            >
              {`${group.heading} (${String(group.moves.length)})`}
            </Button>
          </h4>
        ) : (
          <h4 id={`${id}-heading`} className="hif-heading" data-size="md">
            {group.heading}
          </h4>
        )}
        {open && (
          <Stack gap={4} id={`${id}-moves`}>
            {group.moves.map((item, i) => (
              <MoveRow
                key={item.move.event}
                item={item}
                state={state}
                emphasised={group.key === "now" && i === 0}
                takeable={!blocked && item.missing.length === 0}
                onAsk={onAsk}
              />
            ))}
          </Stack>
        )}
      </Stack>
    </section>
  );
}

interface RowProps {
  item: GroupedMove;
  state: Case["state"];
  emphasised: boolean;
  takeable: boolean;
  onAsk: (item: GroupedMove) => void;
}

function MoveRow({ item, state, emphasised, takeable, onAsk }: RowProps) {
  const { move } = item;
  return (
    <Stack gap={1}>
      {takeable ? (
        <div>
          <Button
            variant={emphasised ? "primary" : "secondary"}
            size={emphasised ? "lg" : "md"}
            onClick={() => {
              onAsk(item);
            }}
          >
            {item.label}
          </Button>
        </div>
      ) : (
        <Text>{item.label}</Text>
      )}
      {move.to_state !== state && (
        <Text size="sm" tone="muted">
          Pasa a: {stateLabel(move.to_state)}
        </Text>
      )}
      <Text size="sm">Fundamento: {move.legal_source}</Text>
      {item.missing.length > 0 && (
        <ul aria-label={`Qué falta para ${item.label}`}>
          {item.missing.map((line) => (
            <li key={line}>
              <Text size="sm" tone="muted">
                Falta acreditar: {line}
              </Text>
            </li>
          ))}
        </ul>
      )}
    </Stack>
  );
}
