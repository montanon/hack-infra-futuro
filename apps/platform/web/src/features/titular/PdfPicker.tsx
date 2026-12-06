import { Text } from "@hif/web/ui";
import { useEffect, useId, useRef } from "react";

import { fileSize } from "./format";

interface Props {
  label: string;
  file: File | null;
  onChange: (file: File | null) => void;
}

/** Choose one PDF from this computer. The kit has no file field yet, so it uses the field's look. */
export function PdfPicker({ label, file, onChange }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    // Once the file is sent (or dropped), the field shows no file either.
    if (file === null && input.current !== null) input.current.value = "";
  }, [file]);
  return (
    <div className="hif-field">
      <label className="hif-field__label" htmlFor={id}>
        {label}
      </label>
      <input
        ref={input}
        id={id}
        className="hif-input titular-file"
        type="file"
        accept="application/pdf,.pdf"
        onChange={(event) => {
          onChange(event.target.files?.[0] ?? null);
        }}
      />
      {file !== null && (
        <Text tone="muted" size="sm">
          {file.name} · {fileSize(file.size)}
        </Text>
      )}
    </div>
  );
}
