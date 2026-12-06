// Every kernel action asks first: an accessible modal that traps focus and closes on Escape.
import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { Button, ConfirmDialog } from ".";

function Harness({ pending = false, onConfirm = vi.fn() }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        onClick={() => {
          setOpen(true);
        }}
      >
        Emitir ICSARA
      </Button>
      <ConfirmDialog
        open={open}
        title="¿Emitir el ICSARA?"
        confirmLabel="Emitir"
        pending={pending}
        onConfirm={onConfirm}
        onCancel={() => {
          setOpen(false);
        }}
      >
        El caso pasará a Esperando Adenda.
      </ConfirmDialog>
    </>
  );
}

describe("ConfirmDialog", () => {
  it("renders nothing while closed", () => {
    render(
      <ConfirmDialog open={false} title="¿Seguro?" onConfirm={vi.fn()} onCancel={vi.fn()}>
        cuerpo
      </ConfirmDialog>
    );
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("is a modal dialog named by its title and described by its body", () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole("button", { name: "Emitir ICSARA" }));
    const dialog = screen.getByRole("dialog", { name: "¿Emitir el ICSARA?" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleDescription("El caso pasará a Esperando Adenda.");
  });

  it("confirms and cancels through its two buttons", () => {
    const onConfirm = vi.fn();
    render(<Harness onConfirm={onConfirm} />);
    fireEvent.click(screen.getByRole("button", { name: "Emitir ICSARA" }));
    fireEvent.click(screen.getByRole("button", { name: "Emitir" }));
    expect(onConfirm).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("moves focus in, keeps Tab inside, closes on Escape and gives focus back", () => {
    render(<Harness />);
    const trigger = screen.getByRole("button", { name: "Emitir ICSARA" });
    trigger.focus();
    fireEvent.click(trigger);
    const confirm = screen.getByRole("button", { name: "Emitir" });
    const cancel = screen.getByRole("button", { name: "Cancelar" });
    expect(confirm).toHaveFocus();

    fireEvent.keyDown(confirm, { key: "Tab" });
    expect(cancel).toHaveFocus();
    fireEvent.keyDown(cancel, { key: "Tab", shiftKey: true });
    expect(confirm).toHaveFocus();
    // Wraps at both ends: from the first back to the last.
    cancel.focus();
    fireEvent.keyDown(cancel, { key: "Tab", shiftKey: true });
    expect(confirm).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
  });

  it("starts on Cancelar for a danger action, so Enter never destroys by accident", () => {
    render(
      <ConfirmDialog
        open
        tone="danger"
        title="¿Desistir?"
        confirmLabel="Desistir"
        onConfirm={vi.fn()}
        onCancel={vi.fn()}
      >
        No se puede deshacer.
      </ConfirmDialog>
    );
    expect(screen.getByRole("button", { name: "Cancelar" })).toHaveFocus();
    expect(screen.getByRole("button", { name: "Desistir" })).toHaveAttribute(
      "data-variant",
      "danger"
    );
  });

  it("while pending, shows the confirm busy and refuses to close", () => {
    const onCancel = vi.fn();
    render(
      <ConfirmDialog open pending title="¿Emitir?" onConfirm={vi.fn()} onCancel={onCancel}>
        cuerpo
      </ConfirmDialog>
    );
    expect(screen.getByRole("button", { name: "Confirmar" })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", { name: "Cancelar" })).toBeDisabled();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(onCancel).not.toHaveBeenCalled();
  });
});
