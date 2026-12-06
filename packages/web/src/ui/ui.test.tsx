import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Badge, Button, Card, EmptyState, Notice, Skeleton } from ".";

const STYLES = path.join(import.meta.dirname, "../styles");

// A colour, length or duration written as a literal instead of a token.
const LITERAL =
  /#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\(|\b\d*\.?\d+(?:px|rem|em|ms|s|vh|vw)\b/i;

function literalsIn(file: string) {
  const css = readFileSync(path.join(STYLES, file), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  return css
    .split("\n")
    .map((line, i) => ({ line: i + 1, text: line.trim() }))
    .filter(({ text }) => !text.startsWith("@import") && LITERAL.test(text));
}

describe("styles", () => {
  it.each([["ui.css"], ["base.css"]])("%s uses tokens only", (file) => {
    expect(literalsIn(file)).toEqual([]);
  });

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
    expect(LITERAL.test("padding: var(--space-3);")).toBe(false);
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
