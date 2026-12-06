import { Button, ConfirmDialog, Notice, Stack, Text, TextArea, TextInput } from "@hif/web/ui";
import { useState, type SyntheticEvent } from "react";

import { newObservationKey, useSubmitObservation, type ParticipationWindow } from "./data";
import { windowTitle } from "./deadlines";
import type { Receipt } from "./receipts";

const MIN = 10;
const MAX = 5000;
const EXCERPT = 200;

/** Four short questions that help a neighbour say what matters; each answer is one sentence. */
const PROMPTS = [
  { key: "worry", label: "¿Qué te preocupa?", lead: "Me preocupa " },
  { key: "where", label: "¿Dónde?", lead: "Dónde: " },
  { key: "part", label: "¿Qué parte del proyecto?", lead: "Parte del proyecto: " },
  { key: "ask", label: "¿Qué le pides al SEA?", lead: "Le pido al SEA " },
] as const;

type Answers = Record<(typeof PROMPTS)[number]["key"], string>;

const EMPTY: Answers = { worry: "", where: "", part: "", ask: "" };

/** A self-check before sending: what makes an observation useful to the evaluation. */
const CRITERIA = [
  "Está fundamentada: explica por qué te preocupa.",
  "Trata sobre la evaluación ambiental del proyecto.",
  "Es legible y clara.",
];

/** The answers as one text, one sentence each; blank answers are left out. */
function compose(answers: Answers): string {
  return PROMPTS.map(({ key, lead }) => {
    const answer = answers[key].trim().replace(/[.\s]+$/, "");
    return answer === "" ? null : `${lead}${answer}.`;
  })
    .filter((line) => line !== null)
    .join("\n");
}

/** A guided observation for one open window: prompts, the text, a checklist, then a confirmation. */
export function ObservationForm({
  caseId,
  window: w,
  onRefused,
  onSent,
}: {
  caseId: number;
  window: ParticipationWindow;
  /** The window no longer takes observations (409). */
  onRefused: () => void;
  onSent: (receipt: Receipt) => void;
}) {
  const [answers, setAnswers] = useState<Answers>(EMPTY);
  const [text, setText] = useState("");
  const [checked, setChecked] = useState(() => CRITERIA.map(() => false));
  const [problem, setProblem] = useState<"short" | "criteria" | null>(null);
  const [confirming, setConfirming] = useState(false);
  // One key per draft: resending the same text after a failure cannot file it twice.
  const [draft, setDraft] = useState(() => ({ key: newObservationKey(), text: "" }));
  const submit = useSubmitObservation(caseId);
  const trimmed = text.trim();

  const answer = (key: keyof Answers, value: string) => {
    const next = { ...answers, [key]: value };
    // The prompts write the text until the citizen edits it by hand; then the text is theirs.
    if (text === compose(answers)) setText(compose(next));
    setAnswers(next);
  };

  const onSubmit = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (trimmed.length < MIN) setProblem("short");
    else if (checked.includes(false)) setProblem("criteria");
    else {
      setProblem(null);
      setConfirming(true);
    }
  };

  const send = () => {
    const key = trimmed === draft.text ? draft.key : newObservationKey();
    setDraft({ key, text: trimmed });
    submit.mutate(
      { processId: w.id, text: trimmed, key },
      {
        onSuccess: (result) => {
          setConfirming(false);
          if (!result.ok) {
            onRefused();
            return;
          }
          onSent({
            id: result.observation.id,
            caseId,
            processId: w.id,
            window: windowTitle(w),
            lastDay: w.closes_on,
            submittedAt: result.observation.submitted_at,
            text: trimmed,
          });
        },
        onError: () => {
          setConfirming(false);
        },
      }
    );
  };

  return (
    <form onSubmit={onSubmit} aria-label={`Observación para ${windowTitle(w)}`}>
      <Stack gap={3}>
        <Text tone="muted" size="sm">
          Responde en pocas palabras; armamos el texto contigo y puedes editarlo.
        </Text>
        {PROMPTS.map(({ key, label }) => (
          <TextInput
            key={key}
            label={label}
            value={answers[key]}
            maxLength={500}
            onChange={(e) => {
              answer(key, e.target.value);
            }}
          />
        ))}
        <TextArea
          label="Tu observación"
          hint="Cuéntale al SEA qué te preocupa o qué debería considerar del proyecto. No incluyas datos personales de otras personas."
          value={text}
          maxLength={MAX}
          onChange={(e) => {
            setText(e.target.value);
          }}
          {...(problem === "short" ? { error: `Escribe al menos ${String(MIN)} caracteres.` } : {})}
        />
        <fieldset>
          <legend>
            <Text size="sm">Antes de enviar, revisa que tu observación:</Text>
          </legend>
          <Stack gap={1}>
            {CRITERIA.map((criterion, i) => (
              <label key={criterion} style={{ display: "flex", gap: "var(--space-2)" }}>
                <input
                  type="checkbox"
                  checked={checked[i] ?? false}
                  onChange={(e) => {
                    const value = e.target.checked;
                    setChecked((all) => all.map((c, j) => (j === i ? value : c)));
                  }}
                />
                <Text size="sm">{criterion}</Text>
              </label>
            ))}
          </Stack>
        </fieldset>
        {problem === "criteria" && (
          <Text size="sm">Marca los tres criterios antes de enviar tu observación.</Text>
        )}
        {submit.data?.ok === false && (
          <Notice tone="warning" title="El plazo ya no está abierto">
            <p>Esta etapa cerró o aún no abre. Tu texto sigue aquí por si quieres copiarlo.</p>
          </Notice>
        )}
        {submit.isError && (
          <Notice tone="danger" title="No se pudo enviar tu observación">
            <p>{submit.error.message}</p>
          </Notice>
        )}
        <div>
          <Button
            type="submit"
            variant="primary"
            loading={submit.isPending}
            disabled={w.status !== "open"}
          >
            Enviar observación
          </Button>
        </div>
      </Stack>
      <ConfirmDialog
        open={confirming}
        title="¿Enviar tu observación?"
        confirmLabel="Enviar"
        cancelLabel="Seguir escribiendo"
        pending={submit.isPending}
        onConfirm={send}
        onCancel={() => {
          setConfirming(false);
        }}
      >
        <p>{trimmed.length > EXCERPT ? `${trimmed.slice(0, EXCERPT)}…` : trimmed}</p>
        <p>No podrás editarla después de enviarla.</p>
      </ConfirmDialog>
    </form>
  );
}
