import { cx } from "./cx";

interface SpinnerProps {
  /** Read by screen readers; omit when the spinner sits inside a labelled control. */
  label?: string;
  className?: string;
}

export function Spinner({ label, className }: SpinnerProps) {
  return label === undefined ? (
    <span className={cx("hif-spinner", className)} aria-hidden="true" />
  ) : (
    <span className={cx("hif-spinner", className)} role="status" aria-label={label} />
  );
}
