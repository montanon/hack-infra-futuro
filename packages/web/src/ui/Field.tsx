import { cx } from "./cx";

import {
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

interface FieldProps {
  label: ReactNode;
  /** Help under the field, always shown. */
  hint?: ReactNode;
  /** Shown in place of nothing when the value is wrong; marks the field invalid. */
  error?: ReactNode;
}

function useField({ hint, error }: FieldProps) {
  const id = useId();
  const hintId = hint === undefined ? undefined : `${id}-hint`;
  const errorId = error === undefined ? undefined : `${id}-error`;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;
  return { id, hintId, errorId, describedBy };
}

function Frame({
  id,
  label,
  hint,
  error,
  hintId,
  errorId,
  children,
}: FieldProps & {
  id: string;
  hintId?: string | undefined;
  errorId?: string | undefined;
  children: ReactNode;
}) {
  return (
    <div className="hif-field" data-invalid={error !== undefined}>
      <label className="hif-field__label" htmlFor={id}>
        {label}
      </label>
      {children}
      {hint !== undefined && (
        <p id={hintId} className="hif-field__hint">
          {hint}
        </p>
      )}
      {error !== undefined && (
        <p id={errorId} className="hif-field__error">
          {error}
        </p>
      )}
    </div>
  );
}

type TextInputProps = FieldProps & Omit<InputHTMLAttributes<HTMLInputElement>, "id">;

export function TextInput({ label, hint, error, className, ...rest }: TextInputProps) {
  const ids = useField({ label, hint, error });
  return (
    <Frame {...ids} label={label} hint={hint} error={error}>
      <input
        {...rest}
        id={ids.id}
        className={cx("hif-input", className)}
        aria-invalid={error !== undefined || undefined}
        aria-describedby={ids.describedBy}
      />
    </Frame>
  );
}

export interface SelectOption {
  value: string;
  label: string;
}

type SelectProps = FieldProps &
  Omit<SelectHTMLAttributes<HTMLSelectElement>, "id"> & { options: SelectOption[] };

export function Select({ label, hint, error, options, className, ...rest }: SelectProps) {
  const ids = useField({ label, hint, error });
  return (
    <Frame {...ids} label={label} hint={hint} error={error}>
      <select
        {...rest}
        id={ids.id}
        className={cx("hif-input hif-select", className)}
        aria-invalid={error !== undefined || undefined}
        aria-describedby={ids.describedBy}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Frame>
  );
}

type TextAreaProps = FieldProps & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "id">;

/** Several lines of text: an answer, a comment. Grows by `rows`; the reader can resize it. */
export function TextArea({ label, hint, error, className, rows = 4, ...rest }: TextAreaProps) {
  const ids = useField({ label, hint, error });
  return (
    <Frame {...ids} label={label} hint={hint} error={error}>
      <textarea
        {...rest}
        rows={rows}
        id={ids.id}
        className={cx("hif-input hif-textarea", className)}
        aria-invalid={error !== undefined || undefined}
        aria-describedby={ids.describedBy}
      />
    </Frame>
  );
}
