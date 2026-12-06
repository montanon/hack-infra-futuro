import type { HTMLAttributes, ReactNode } from "react";

import { cx } from "./cx";

type Level = 1 | 2 | 3 | 4;

interface HeadingProps extends HTMLAttributes<HTMLHeadingElement> {
  level?: Level;
  /** Visual size, independent of the outline level. `display` is the hero gradient. */
  size?: "display" | "xl" | "lg" | "md";
}

const TAG_OF = { 1: "h1", 2: "h2", 3: "h3", 4: "h4" } as const;
const SIZE_OF: Record<Level, NonNullable<HeadingProps["size"]>> = {
  1: "xl",
  2: "lg",
  3: "md",
  4: "md",
};

export function Heading({ level = 2, size, className, ...rest }: HeadingProps) {
  const Tag = TAG_OF[level];
  return (
    <Tag {...rest} className={cx("hif-heading", className)} data-size={size ?? SIZE_OF[level]} />
  );
}

interface TextProps extends HTMLAttributes<HTMLParagraphElement> {
  tone?: "default" | "muted";
  size?: "sm" | "md" | "lg";
  /** Caps the line length for comfortable reading. */
  prose?: boolean;
}

export function Text({
  tone = "default",
  size = "md",
  prose = false,
  className,
  ...rest
}: TextProps) {
  return (
    <p
      {...rest}
      className={cx("hif-text", className)}
      data-tone={tone}
      data-size={size}
      data-measure={prose ? "prose" : undefined}
    />
  );
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return <p className="hif-eyebrow">{children}</p>;
}

/** Text only screen readers get. */
export function VisuallyHidden({ children }: { children: ReactNode }) {
  return <span className="hif-sr-only">{children}</span>;
}
