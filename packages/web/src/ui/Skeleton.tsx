import { Stack } from "./Layout";

interface SkeletonProps {
  /** How many lines of placeholder text; the last one is shorter. */
  lines?: number;
  /** Read by screen readers while the content loads. */
  label?: string;
}

/** Where content will appear: keeps the layout still while data loads. */
export function Skeleton({ lines = 3, label = "Cargando" }: SkeletonProps) {
  return (
    <Stack gap={2} role="status" aria-label={label} aria-busy="true">
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="hif-skeleton" />
      ))}
    </Stack>
  );
}
