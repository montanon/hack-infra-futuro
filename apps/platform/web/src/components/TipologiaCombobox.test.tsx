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
});
