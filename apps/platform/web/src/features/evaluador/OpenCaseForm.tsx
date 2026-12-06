import { Button, Stack, TextInput } from "@hif/web/ui";
import { useState, type SyntheticEvent } from "react";

import { caseNumber } from "./address";

interface Props {
  onOpen: (caseId: number) => void;
  initial?: number | null;
}

/** Opens a case by its number; refuses anything but a positive whole number. */
export function OpenCaseForm({ onOpen, initial = null }: Props) {
  const [draft, setDraft] = useState(initial === null ? "" : String(initial));
  const [invalid, setInvalid] = useState(false);

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    const n = caseNumber(draft);
    setInvalid(n === null);
    if (n !== null) onOpen(n);
  };

  return (
    <form onSubmit={submit} aria-label="Abrir un caso">
      <Stack direction="row" gap={3} align="end">
        <TextInput
          label="Número de caso"
          inputMode="numeric"
          value={draft}
          onChange={(e) => {
            setDraft(e.target.value);
          }}
          error={invalid ? "Escribe un número de caso válido." : undefined}
        />
        <Button type="submit" variant="primary">
          Abrir
        </Button>
      </Stack>
    </form>
  );
}
