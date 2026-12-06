import { ToastProvider } from "@hif/web/ui";
import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Case } from "@/api/client";

import type { Role } from "../roles";
import { CaseWorkspace } from "./CaseWorkspace";
import { DETAILS, ST5, SUMMARIES } from "./fixtures";

const DETAIL_OF: Record<number, Case | undefined> = DETAILS;

// The API, as the role's data code hands it to the workspace.
const source = {
  listCases: vi.fn(),
  getCase: vi.fn(),
  isFollowing: vi.fn(),
  setFollowing: vi.fn(),
};

function serve(follows: Record<number, boolean> = {}) {
  source.listCases.mockResolvedValue(SUMMARIES);
  source.getCase.mockImplementation((id: number) => Promise.resolve(DETAIL_OF[id]));
  source.isFollowing.mockImplementation((id: number) => Promise.resolve(follows[id] === true));
  source.setFollowing.mockResolvedValue(undefined);
}

function show(role: Role = "titular", props: Partial<Parameters<typeof CaseWorkspace>[0]> = {}) {
  return renderWithQuery(
    <ToastProvider>
      <CaseWorkspace role={role} source={source} {...props} />
    </ToastProvider>
  );
}

const chips = () => screen.getByRole("group", { name: "Filtrar proyectos" });
const chip = (name: RegExp) => within(chips()).getByRole("button", { name });
const table = () => screen.getByRole("table", { name: "Proyectos" });
const rowNames = () =>
  within(table())
    .getAllByRole("row")
    .slice(1)
    .map((r) => within(r).getByTestId("row-name").textContent);

beforeEach(() => {
  for (const fn of Object.values(source)) fn.mockReset();
  window.history.replaceState(null, "", "/?screen=titular");
});

describe("CaseWorkspace", () => {
  it("asks each role's own source for its list, so a role switch never reuses another role's list", async () => {
    serve();
    const titular = { ...source, listCases: vi.fn(() => Promise.resolve(SUMMARIES.slice(0, 1))) };
    const vecino = { ...source, listCases: vi.fn(() => Promise.resolve(SUMMARIES)) };
    renderWithQuery(
      <ToastProvider>
        <CaseWorkspace role="titular" source={titular} />
        <CaseWorkspace role="vecino" source={vecino} />
      </ToastProvider>
    );
    await waitFor(() => {
      expect(titular.listCases).toHaveBeenCalled();
      expect(vecino.listCases).toHaveBeenCalled();
    });
  });

  it("lists up to 100 cases with mode, fork point, stage, deadline and the next move", async () => {
    serve();
    show();
    fireEvent.click(await screen.findByRole("button", { name: /^Todos/ }));
    expect(source.listCases).toHaveBeenCalledWith({ limit: 100 });
    const fork = await within(table()).findByText("#41 · desde el paso 142");
    const row = fork.closest("tr") as HTMLElement;
    expect(within(row).getByText("Kimal – Lo Aguirre")).toBeInTheDocument();
    expect(within(row).getByText("SIMULACIÓN")).toBeInTheDocument();
    expect(await within(row).findByText("EIA")).toBeInTheDocument();
    expect(within(row).getByText("4. ICSARA y Adenda")).toBeInTheDocument();
    expect(within(row).getByText("Participación cierra el 12 dic · 4 días hábiles")).toBeVisible();
    expect(within(row).getByText("Te toca: Presentar la Adenda")).toBeInTheDocument();
    expect(within(table()).getByText("EXPEDIENTE REAL")).toBeInTheDocument();
    expect(await within(table()).findByText("#7 · iniciada el 6 dic")).toBeInTheDocument();
  });

  it("asks each case for the role's moves", async () => {
    serve();
    show("evaluador");
    await waitFor(() => {
      expect(source.getCase).toHaveBeenCalledWith(41, "sea");
    });
  });

  it("opens on Te toca for the titular, counting only cases with a move", async () => {
    serve();
    show();
    await waitFor(() => {
      expect(chip(/^Te toca/)).toHaveTextContent("Te toca 1");
    });
    expect(chip(/^Te toca/)).toHaveAttribute("aria-pressed", "true");
    expect(rowNames()).toEqual(["Kimal – Lo Aguirre"]);
  });

  it("waits for the moves before saying nothing is waiting", async () => {
    serve();
    source.getCase.mockReturnValue(new Promise(() => undefined));
    show();
    expect(await screen.findByRole("status", { name: "Buscando lo que te toca" })).toBeVisible();
    expect(screen.queryByText("Nada te espera por ahora")).not.toBeInTheDocument();
    expect(chip(/^Te toca/)).toHaveTextContent(/^Te toca$/);
  });

  it("says it could not see the moves when every case fails, with a retry", async () => {
    serve();
    source.getCase.mockRejectedValue(new Error("down"));
    show();
    expect(await screen.findByText("No pudimos ver lo que te toca")).toBeInTheDocument();
    expect(screen.queryByText("Nada te espera por ahora")).not.toBeInTheDocument();
    expect(chip(/^Te toca/)).toHaveTextContent(/^Te toca$/);
    source.getCase.mockImplementation((id: number) => Promise.resolve(DETAIL_OF[id]));
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    await waitFor(() => {
      expect(rowNames()).toEqual(["Kimal – Lo Aguirre"]);
    });
    expect(chip(/^Te toca/)).toHaveTextContent("Te toca 1");
  });

  it("opens on Seguidos for the vecino, with its empty state", async () => {
    serve();
    show("vecino");
    expect(await screen.findByText("Aún no sigues ningún proyecto")).toBeInTheDocument();
    expect(chip(/^Seguidos/)).toHaveAttribute("aria-pressed", "true");
  });

  it("follows a case at once from its star, and hides the star on the real expediente", async () => {
    serve({ 41: true });
    show("vecino");
    await waitFor(() => {
      expect(chip(/^Seguidos/)).toHaveTextContent("Seguidos 1");
    });
    fireEvent.click(chip(/^Todos/));
    expect(screen.queryByRole("button", { name: /seguir.*real/i })).not.toBeInTheDocument();
    const realRow = within(table()).getByText("EXPEDIENTE REAL").closest("tr") as HTMLElement;
    expect(within(realRow).queryByRole("button")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Seguir Datacenter ST5" }));
    expect(chip(/^Seguidos/)).toHaveTextContent("Seguidos 2");
    expect(screen.getByRole("button", { name: "Dejar de seguir Datacenter ST5" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    await waitFor(() => {
      expect(source.setFollowing).toHaveBeenCalledWith(7, true);
    });
  });

  it("undoes the star and says so when following fails", async () => {
    serve();
    source.setFollowing.mockRejectedValue(new Error("no"));
    show("vecino");
    fireEvent.click(await screen.findByRole("button", { name: /^Todos/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Seguir Datacenter ST5" }));
    expect(await screen.findByText("No se pudo seguir el proyecto")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Seguir Datacenter ST5" })).toBeInTheDocument();
  });

  it("searches by name or SEIA id", async () => {
    serve();
    show("evaluador");
    fireEvent.click(await screen.findByRole("button", { name: /^Todos/ }));
    const search = screen.getByRole("searchbox", { name: "Buscar por nombre o ID SEIA" });
    fireEvent.change(search, { target: { value: "2160000001" } });
    expect(rowNames()).toEqual(["Datacenter ST5"]);
    fireEvent.change(search, { target: { value: "nada" } });
    expect(screen.getByText("Ningún proyecto coincide con «nada»")).toBeInTheDocument();
  });

  it("sorts by name", async () => {
    serve();
    show("evaluador");
    fireEvent.click(await screen.findByRole("button", { name: /^Todos/ }));
    fireEvent.change(screen.getByRole("combobox", { name: "Ordenar por" }), {
      target: { value: "nombre" },
    });
    expect(rowNames()).toEqual(["Datacenter ST5", "Kimal – Lo Aguirre", "Kimal – Lo Aguirre"]);
  });

  it("collapses older simulations of a project", async () => {
    serve();
    show("evaluador");
    fireEvent.click(await screen.findByRole("button", { name: /^Todos/ }));
    const older = screen.getByText("Simulaciones anteriores (1)");
    expect(older.closest("details")).not.toHaveAttribute("open");
    expect(within(older.closest("details") as HTMLElement).getByText("#38")).toBeInTheDocument();
  });

  it("opens a row in the role's home with the case in the address", async () => {
    serve();
    const popped = vi.fn();
    window.addEventListener("popstate", popped);
    show("evaluador");
    fireEvent.click(await screen.findByRole("button", { name: /^Todos/ }));
    const before = window.history.length;
    fireEvent.click(within(table()).getByText("Datacenter ST5"));
    expect(window.location.search).toBe("?screen=evaluador&caso=7");
    expect(window.history.length).toBe(before + 1);
    expect(popped).toHaveBeenCalled();
    window.removeEventListener("popstate", popped);
  });

  it("takes the role's columns and next move", async () => {
    serve();
    show("evaluador", {
      nextMove: (c) => (c.id === 7 ? { label: "Acoger a trámite" } : null),
      columns: [{ key: "extra", header: "Espera a", render: () => "SEA" }],
    });
    await waitFor(() => {
      expect(rowNames()).toEqual(["Datacenter ST5"]);
    });
    expect(screen.getByText("Te toca: Acoger a trámite")).toBeInTheDocument();
    expect(within(table()).getByRole("columnheader", { name: "Espera a" })).toBeInTheDocument();
  });

  it("asks at most 20 cases for their moves", async () => {
    const many = Array.from({ length: 30 }, (_, i) => ({
      ...ST5,
      id: i + 100,
      project: { id: i + 100, name: `Proyecto ${String(i)}` },
    }));
    source.listCases.mockResolvedValue(many);
    source.getCase.mockResolvedValue(DETAILS[7]);
    source.isFollowing.mockResolvedValue(false);
    show();
    await waitFor(() => {
      expect(source.getCase).toHaveBeenCalledTimes(20);
    });
  });

  it("shows loading, then an error with a retry", async () => {
    source.listCases.mockRejectedValueOnce(new Error("down"));
    show();
    expect(screen.getByRole("status", { name: "Cargando proyectos" })).toBeInTheDocument();
    expect(await screen.findByText("No pudimos cargar los proyectos")).toBeInTheDocument();
    serve();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("table", { name: "Proyectos" })).toBeInTheDocument();
  });

  it("says when there are no projects at all", async () => {
    source.listCases.mockResolvedValue([]);
    show("evaluador");
    expect(await screen.findByText("Aún no hay proyectos")).toBeInTheDocument();
  });
});
