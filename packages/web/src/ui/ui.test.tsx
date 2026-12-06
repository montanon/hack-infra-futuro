import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Badge, Button, Card, EmptyState, Notice, Skeleton } from ".";

const STYLES = path.join(import.meta.dirname, "../styles");

// A colour, length or duration written as a literal instead of a token. Angles, `fr` and
// percentages are geometry (a gradient's direction, a grid track), not design values.
const COLOUR = /#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|hwb|oklch|oklab|lab|lch|color)\(/i;
const NAMED =
  /:\s*[^;]*\b(?:white|black|red|green|blue|gray|grey|orange|yellow|purple|pink|brown)\b/i;
const LENGTH =
  /\b\d*\.?\d+(?:px|r?em|ex|ch|pt|pc|cm|mm|in|q|[dsl]?v[hwib]|vmin|vmax|cq[whib]|ms|s)\b/i;
const LITERAL = new RegExp([COLOUR, NAMED, LENGTH].map((r) => r.source).join("|"), "i");

function literalsIn(file: string) {
  const css = readFileSync(path.join(STYLES, file), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  return css
    .split("\n")
    .map((line, i) => ({ line: i + 1, text: line.trim() }))
    .filter(({ text }) => !text.startsWith("@import") && LITERAL.test(text));
}

describe("styles", () => {
  it.each([["ui.css"], ["kit.css"], ["overlay.css"], ["base.css"], ["index.css"]])(
    "%s uses tokens only",
    (file) => {
      expect(literalsIn(file)).toEqual([]);
    }
  );

  it("sets a component's default tone without specificity, so [data-tone] always wins", () => {
    // A `.hif-notice { --notice-fg: … }` rule ties with `[data-tone="danger"]` and, written later,
    // painted every danger notice blue. Defaults belong in `:where(.hif-…)`.
    const css = readFileSync(path.join(STYLES, "ui.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const offenders = [...css.matchAll(/([^{}]+)\{([^}]*)\}/g)]
      .filter(([, , body]) => /--(?:notice|badge)-(?:fg|bg)\s*:/.test(body ?? ""))
      .map(([, selector]) => (selector ?? "").trim())
      .filter((selector) => !selector.startsWith(":where(") && !selector.includes("[data-tone="));
    expect(offenders).toEqual([]);
  });

  it("the literal check catches a raw colour and a raw size", () => {
    expect(LITERAL.test("color: #ff0000;")).toBe(true);
    expect(LITERAL.test("padding: 12px;")).toBe(true);
    expect(LITERAL.test("min-height: 100dvh;")).toBe(true);
    expect(LITERAL.test("width: 60ch;")).toBe(true);
    expect(LITERAL.test("color: white;")).toBe(true);
    expect(LITERAL.test("transition: opacity 200ms;")).toBe(true);
    expect(LITERAL.test("padding: var(--space-3);")).toBe(false);
    expect(LITERAL.test("grid-template-columns: repeat(2, 1fr);")).toBe(false);
    expect(LITERAL.test("background: linear-gradient(90deg, transparent, var(--x));")).toBe(false);
  });
});

describe("Button", () => {
  it("renders its variant and size for the stylesheet", () => {
    render(
      <Button variant="primary" size="lg">
        Save
      </Button>
    );
    const button = screen.getByRole("button", { name: "Save" });
    expect(button).toHaveAttribute("data-variant", "primary");
    expect(button).toHaveAttribute("data-size", "lg");
    expect(button).toHaveAttribute("type", "button");
  });

  it("blocks clicks and announces itself busy while loading", () => {
    const onClick = vi.fn();
    render(
      <Button loading onClick={onClick}>
        Save
      </Button>
    );
    const button = screen.getByRole("button", { name: "Save" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    button.click();
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("Notice", () => {
  it("announces danger as an alert", () => {
    render(<Notice tone="danger" title="Could not save" />);
    expect(screen.getByRole("alert")).toHaveTextContent("Could not save");
  });

  it("keeps information polite", () => {
    render(<Notice title="Saved" />);
    expect(screen.getByRole("status")).toHaveTextContent("Saved");
  });
});

describe("Card, Badge, EmptyState, Skeleton", () => {
  it("renders a card's title, description and actions", () => {
    render(
      <Card title="Proyecto" description="En evaluación" actions={<Badge tone="info">DIA</Badge>}>
        body
      </Card>
    );
    expect(screen.getByRole("heading", { name: "Proyecto" })).toBeInTheDocument();
    expect(screen.getByText("En evaluación")).toBeInTheDocument();
    expect(screen.getByText("DIA")).toHaveAttribute("data-tone", "info");
  });

  it("renders an empty state with its action", () => {
    render(<EmptyState title="No projects" action={<Button>Add one</Button>} />);
    expect(screen.getByText("No projects")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add one" })).toBeInTheDocument();
  });

  it("labels a skeleton for screen readers", () => {
    render(<Skeleton lines={2} label="Loading projects" />);
    expect(screen.getByRole("status", { name: "Loading projects" })).toHaveAttribute(
      "aria-busy",
      "true"
    );
  });
});
