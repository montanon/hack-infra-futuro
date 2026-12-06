import { Button, Card, ConfirmDialog, Stack, Text, useToast } from "@hif/web/ui";
import { useState } from "react";

import type { HistoryRow } from "../case/seiaStages";
import { simulationPresets, type SimulationPreset } from "./presets";

/** What opening a simulation answered: the new case, the procedure's refusal, or not allowed. */
export type StartOutcome =
  | { ok: true; id: number }
  | { ok: false; kind: "rejected"; reason: string; legalSource: string | null }
  | { ok: false; kind: "forbidden" };

/** Opens a simulation of `replayCaseId` after its step `uptoSeq` (a feature's data.ts). */
export type StartSimulation = (replayCaseId: number, uptoSeq: number) => Promise<StartOutcome>;

interface Props {
  caseData: { id: number; mode: string; history: readonly HistoryRow[] };
  start: StartSimulation;
  /** Goes to the new simulation once it is open. */
  onOpened: (simulationId: number) => void;
}

const presetName = (p: SimulationPreset) => (p.day === null ? p.label : `${p.label} · ${p.day}`);

/**
 * "Simular desde aquí": on a real expediente, a new simulation from one of the moments its own
 * history reached. Asked first; the real expediente never changes. Nothing on a simulation, or
 * on a real case that reached none of them.
 */
export function SimulateFromHere({ caseData, start, onOpened }: Props) {
  const toast = useToast();
  const [asking, setAsking] = useState<SimulationPreset | null>(null);
  const [pending, setPending] = useState(false);
  const presets = caseData.mode === "replay" ? simulationPresets(caseData.history) : [];
  if (presets.length === 0) return null;

  const confirm = async () => {
    if (asking === null) return;
    setPending(true);
    try {
      const outcome = await start(caseData.id, asking.seq);
      if (outcome.ok) {
        toast({
          tone: "success",
          title: `Simulación abierta desde el paso ${String(asking.seq)} del expediente real.`,
        });
        onOpened(outcome.id);
      } else if (outcome.kind === "rejected") {
        const source = outcome.legalSource ?? "ninguna regla permite este paso aquí";
        toast({
          tone: "error",
          title: `El procedimiento no permite este paso: ${outcome.reason}. Fuente: ${source}.`,
        });
      } else {
        toast({ tone: "error", title: "Solo quien evalúa puede iniciar una simulación." });
      }
    } catch {
      toast({ tone: "error", title: "No se pudo abrir la simulación. Inténtalo de nuevo." });
    } finally {
      setPending(false);
      setAsking(null);
    }
  };

  return (
    <Card
      title="Simular desde aquí"
      aria-label="Simular desde aquí"
      description="Abre una simulación nueva con los pasos reales de este expediente hasta el momento que elijas."
    >
      <Stack direction="row" gap={2}>
        {presets.map((p) => (
          <Button
            key={p.key}
            onClick={() => {
              setAsking(p);
            }}
          >
            {presetName(p)}
          </Button>
        ))}
      </Stack>
      <ConfirmDialog
        open={asking !== null}
        title={asking === null ? "" : `Simular desde «${asking.label}»`}
        confirmLabel="Simular"
        pending={pending}
        onConfirm={() => {
          void confirm();
        }}
        onCancel={() => {
          setAsking(null);
        }}
      >
        <Text>
          Se abrirá una simulación nueva desde el paso {String(asking?.seq ?? "")} del expediente
          real; el expediente real no cambia.
        </Text>
      </ConfirmDialog>
    </Card>
  );
}
