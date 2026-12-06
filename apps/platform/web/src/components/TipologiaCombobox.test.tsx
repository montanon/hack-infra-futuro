/**
 * The combobox's structural invariant (HIF-159). In a real browser, a click on
 * non-interactive content inside a <label> is forwarded to the labeled control — the label's
 * activation behavior. With the option list inside the label, clicking an option ran the
 * option's own click (select + close) and THEN the forwarded click on the input re-opened the
 * list and wiped the query: the click neither selected nor closed, only in real browsers —
 * jsdom never forwards, which is why the bug passed every jsdom test. The behavioral
 * reproduction lives in the PR's browser evidence; what jsdom can pin is the invariant.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { TipologiaCombobox } from "./TipologiaCombobox";

describe("TipologiaCombobox", () => {
  it("keeps the option list outside the input's label, so a click on an option is never forwarded to the input", () => {
    render(<TipologiaCombobox value={null} onChange={vi.fn()} />);
    fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));

    const listbox = screen.getByRole("listbox");
    expect(listbox.closest("label")).toBeNull();
  });

  it("still takes its accessible name from the label", () => {
    render(<TipologiaCombobox value={null} onChange={vi.fn()} />);
    expect(screen.getByRole("combobox", { name: "Tipología" })).toBeInTheDocument();
  });

  it("clicking an option selects it and closes the list", () => {
    const onChange = vi.fn();
    render(<TipologiaCombobox value={null} onChange={onChange} />);
    fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));
    fireEvent.click(screen.getByRole("option", { name: /e\.1 — Aeropuertos/ }));

    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ letra: "e.1" }));
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("opens the full tipología list on click, before any typing", () => {
    render(<TipologiaCombobox value={null} onChange={vi.fn()} />);

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));

    const options = screen.getAllByRole("option");
    // The whole official catalog is offered, not a few suggestions: dozens of entries,
    // each named in natural language with its letter.
    expect(options.length).toBeGreaterThan(50);
    expect(
      screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ })
    ).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /e\.1 — Aeropuertos/ })).toBeInTheDocument();
  });

  it("filters the list as the user types, in natural language", () => {
    render(<TipologiaCombobox value={null} onChange={vi.fn()} />);
    const combobox = screen.getByRole("combobox", { name: "Tipología" });

    fireEvent.click(combobox);
    fireEvent.change(combobox, { target: { value: "almacenamiento" } });

    expect(
      screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ })
    ).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Aeropuertos/ })).not.toBeInTheDocument();
  });

  it("chooses with the keyboard: arrows move through the list and Enter selects", () => {
    const onChange = vi.fn();
    render(<TipologiaCombobox value={null} onChange={onChange} />);
    const combobox = screen.getByRole("combobox", { name: "Tipología" });

    fireEvent.click(combobox);
    // The first option is pre-highlighted; one ArrowDown moves to the second (a.2).
    fireEvent.keyDown(combobox, { key: "ArrowDown" });
    fireEvent.keyDown(combobox, { key: "Enter" });

    // The field's displayed value is the parent's state; what the combobox owns is the call.
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ letra: "a.2" }));
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("closes the list on Escape without choosing a tipología", () => {
    const onChange = vi.fn();
    render(<TipologiaCombobox value={null} onChange={onChange} />);
    const combobox = screen.getByRole("combobox", { name: "Tipología" });

    fireEvent.click(combobox);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.keyDown(combobox, { key: "Escape" });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("closes the list when the click lands outside, without choosing a tipología", () => {
    const onChange = vi.fn();
    render(<TipologiaCombobox value={null} onChange={onChange} />);
    const combobox = screen.getByRole("combobox", { name: "Tipología" });

    fireEvent.click(combobox);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.mouseDown(document.body);

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("closes the list when focus leaves the combobox, without choosing a tipología", () => {
    render(<TipologiaCombobox value={null} onChange={vi.fn()} />);
    const combobox = screen.getByRole("combobox", { name: "Tipología" });

    fireEvent.click(combobox);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.blur(combobox, { relatedTarget: document.body });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("still selects the option the user clicks, even though the click blurs the input", () => {
    const onChange = vi.fn();
    render(<TipologiaCombobox value={null} onChange={onChange} />);
    const combobox = screen.getByRole("combobox", { name: "Tipología" });

    fireEvent.click(combobox);
    const option = screen.getByRole("option", { name: /e\.1 — Aeropuertos/ });
    // A real click on an option first presses the mouse (outside-close must spare it) and
    // blurs the input with no focus target — the selection must still land.
    fireEvent.mouseDown(option);
    fireEvent.blur(combobox, { relatedTarget: null });
    fireEvent.click(option);

    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ letra: "e.1" }));
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });
});
