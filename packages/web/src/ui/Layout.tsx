import type { CSSProperties, HTMLAttributes } from "react";

import { cx, space, type Space } from "./cx";

type Gap = CSSProperties & { "--gap"?: string; "--grid-min"?: string };

interface StackProps extends HTMLAttributes<HTMLDivElement> {
  direction?: "column" | "row";
  gap?: Space;
  align?: "start" | "center" | "end";
  justify?: "between" | "center";
}

/** One-dimensional layout with a gap from the space scale. */
export function Stack({
  direction = "column",
  gap = 4,
  align,
  justify,
  className,
  style,
  ...rest
}: StackProps) {
  const vars: Gap = { ...style, "--gap": space(gap) };
  return (
    <div
      {...rest}
      className={cx("hif-stack", className)}
      style={vars}
      data-direction={direction}
      data-align={align}
      data-justify={justify}
    />
  );
}

interface GridProps extends HTMLAttributes<HTMLDivElement> {
  gap?: Space;
  /** The narrowest a column may get before the grid wraps: a size token, `var(--size-…)`. */
  min?: `var(--${string})`;
}

/** Responsive columns that wrap on their own: no breakpoints to maintain. */
export function Grid({ gap = 4, min, className, style, ...rest }: GridProps) {
  const vars: Gap = {
    ...style,
    "--gap": space(gap),
    ...(min === undefined ? {} : { "--grid-min": min }),
  };
  return <div {...rest} className={cx("hif-grid", className)} style={vars} />;
}

/** The centred page column. */
export function Page({ className, ...rest }: HTMLAttributes<HTMLElement>) {
  return <main {...rest} className={cx("hif-page", className)} />;
}
