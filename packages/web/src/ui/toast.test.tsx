// Short-lived feedback after an action: announced, dismissible, gone after a while.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Button, ToastProvider, useToast, type ToastInput } from ".";

function Fire({ toast }: { toast: ToastInput }) {
  const show = useToast();
  return (
    <Button
      onClick={() => {
        show(toast);
      }}
    >
      Lanzar
    </Button>
  );
}

describe("Toast", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("announces a success politely in a live region and dismisses it on its own", () => {
    render(
      <ToastProvider duration={4000}>
        <Fire
          toast={{
            tone: "success",
            title: "Listo: se emitió el ICSARA.",
            body: "El caso pasó a Esperando Adenda.",
          }}
        />
      </ToastProvider>
    );
    const region = screen.getByRole("region", { name: "Notificaciones" });
    expect(region).toHaveAttribute("aria-live", "polite");
    fireEvent.click(screen.getByRole("button", { name: "Lanzar" }));
    expect(screen.getByRole("status")).toHaveTextContent("Listo: se emitió el ICSARA.");
    expect(screen.getByRole("status")).toHaveTextContent("El caso pasó a Esperando Adenda.");
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("raises an error as an alert in the danger tone", () => {
    render(
      <ToastProvider>
        <Fire toast={{ tone: "error", title: "El procedimiento no permite este paso." }} />
      </ToastProvider>
    );
    fireEvent.click(screen.getByRole("button", { name: "Lanzar" }));
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("El procedimiento no permite este paso.");
    expect(alert).toHaveAttribute("data-tone", "danger");
  });

  it("closes a toast with its Cerrar button and stacks several", () => {
    render(
      <ToastProvider>
        <Fire toast={{ tone: "success", title: "Guardado" }} />
      </ToastProvider>
    );
    fireEvent.click(screen.getByRole("button", { name: "Lanzar" }));
    fireEvent.click(screen.getByRole("button", { name: "Lanzar" }));
    expect(screen.getAllByRole("status")).toHaveLength(2);
    screen
      .getAllByRole("button", { name: "Cerrar aviso" })
      .slice(0, 1)
      .forEach((close) => {
        fireEvent.click(close);
      });
    expect(screen.getAllByRole("status")).toHaveLength(1);
  });

  it("refuses to run outside its provider, so a missing provider fails loudly in tests", () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    expect(() => render(<Fire toast={{ tone: "success", title: "x" }} />)).toThrow(/ToastProvider/);
  });
});
