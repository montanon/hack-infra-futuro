// The pieces most screens need (HIF-84): shell, navigation, panel, tabs, table, form fields, stat.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  AppShell,
  Nav,
  Panel,
  Select,
  SplitView,
  Stat,
  Table,
  Tabs,
  TextArea,
  TextInput,
  restoreTheme,
  ThemeToggle,
} from ".";

describe("AppShell and Nav", () => {
  it("frames the screen with a banner, its navigation, the main area and an optional panel", () => {
    render(
      <AppShell
        brand="Plataforma"
        nav={
          <Nav
            label="Pantallas"
            current="map"
            items={[
              { id: "map", label: "Mapa", href: "?screen=map" },
              { id: "list", label: "Lista", href: "?screen=list" },
            ]}
          />
        }
        panel={<Panel title="Detalle">contenido</Panel>}
      >
        <p>pantalla</p>
      </AppShell>
    );
    expect(screen.getByRole("banner")).toHaveTextContent("Plataforma");
    expect(screen.getByRole("main")).toHaveTextContent("pantalla");
    expect(screen.getByRole("complementary", { name: "Detalle" })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Pantallas" });
    expect(within(nav).getByRole("link", { name: "Mapa" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Lista" })).not.toHaveAttribute("aria-current");
  });
});

describe("Panel", () => {
  it("closes from its button and from Escape", () => {
    const onClose = vi.fn();
    render(
      <Panel title="Proyecto" onClose={onClose}>
        cuerpo
      </Panel>
    );
    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));
    fireEvent.keyDown(screen.getByRole("complementary", { name: "Proyecto" }), { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("has no close button when it cannot close", () => {
    render(<Panel title="Fijo">cuerpo</Panel>);
    expect(screen.queryByRole("button", { name: "Cerrar" })).not.toBeInTheDocument();
  });
});

describe("Tabs", () => {
  const tabs = [
    { id: "a", label: "Resumen", content: <p>uno</p> },
    { id: "b", label: "Etapas", content: <p>dos</p> },
    { id: "c", label: "Documentos", content: <p>tres</p> },
  ];

  it("shows the selected tab's panel and switches on click", () => {
    render(<Tabs label="Expediente" tabs={tabs} />);
    expect(screen.getByRole("tabpanel")).toHaveTextContent("uno");
    fireEvent.click(screen.getByRole("tab", { name: "Etapas" }));
    expect(screen.getByRole("tab", { name: "Etapas" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("dos");
  });

  it("moves with the arrow keys, Home and End, wrapping around", () => {
    render(<Tabs label="Expediente" tabs={tabs} />);
    const first = screen.getByRole("tab", { name: "Resumen" });
    fireEvent.keyDown(first, { key: "ArrowLeft" });
    expect(screen.getByRole("tab", { name: "Documentos" })).toHaveFocus();
    fireEvent.keyDown(screen.getByRole("tab", { name: "Documentos" }), { key: "Home" });
    expect(first).toHaveFocus();
    expect(screen.getByRole("tabpanel")).toHaveTextContent("uno");
    fireEvent.keyDown(first, { key: "End" });
    expect(screen.getByRole("tabpanel")).toHaveTextContent("tres");
  });

  it("lets only the selected tab take focus with Tab", () => {
    render(<Tabs label="Expediente" tabs={tabs} />);
    expect(screen.getByRole("tab", { name: "Resumen" })).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: "Etapas" })).toHaveAttribute("tabindex", "-1");
  });
});

interface Row {
  id: string;
  name: string;
  mw: number;
}

const rows: Row[] = [
  { id: "1", name: "Parque Solar Norte", mw: 120 },
  { id: "2", name: "Línea Kimal", mw: 3000 },
];

describe("Table", () => {
  const columns = [
    { key: "name", header: "Proyecto", render: (r: Row) => r.name },
    { key: "mw", header: "MW", align: "end" as const, render: (r: Row) => r.mw },
  ];

  it("renders a header and one row per item", () => {
    render(<Table caption="Proyectos" columns={columns} rows={rows} rowKey={(r) => r.id} />);
    const table = screen.getByRole("table", { name: "Proyectos" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent)
    ).toEqual(["Proyecto", "MW"]);
    expect(within(table).getAllByRole("row")).toHaveLength(3);
  });

  it("shows its empty state when there are no rows", () => {
    render(<Table caption="Proyectos" columns={columns} rows={[]} rowKey={(r) => r.id} />);
    expect(screen.getByText("Sin resultados")).toBeInTheDocument();
  });

  it("opens a row by click and by Enter when rows are actionable", () => {
    const onRowClick = vi.fn();
    render(
      <Table
        caption="Proyectos"
        columns={columns}
        rows={rows}
        rowKey={(r) => r.id}
        onRowClick={onRowClick}
      />
    );
    const kimal = screen.getByRole("row", { name: /Línea Kimal/ });
    fireEvent.click(kimal);
    fireEvent.keyDown(kimal, { key: "Enter" });
    expect(onRowClick).toHaveBeenCalledTimes(2);
    expect(onRowClick).toHaveBeenLastCalledWith(rows[1]);
  });
});

describe("TextInput, TextArea and Select", () => {
  it("labels the text area, describes its hint and passes the value through", () => {
    const onChange = vi.fn();
    render(
      <TextArea label="Respuesta" hint="Responde la observación" value="" onChange={onChange} />
    );
    const area = screen.getByRole("textbox", { name: "Respuesta" });
    expect(area.tagName).toBe("TEXTAREA");
    expect(area).toHaveAccessibleDescription("Responde la observación");
    fireEvent.change(area, { target: { value: "Se aclara" } });
    expect(onChange).toHaveBeenCalled();
  });

  it("labels the input and describes its hint and error", () => {
    render(<TextInput label="Comuna" hint="Como en el SEIA" error="Requerida" />);
    const input = screen.getByRole("textbox", { name: "Comuna" });
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("Como en el SEIA Requerida");
  });

  it("labels the select and lists its options", () => {
    const onChange = vi.fn();
    render(
      <Select
        label="Instrumento"
        value="DIA"
        onChange={onChange}
        options={[
          { value: "DIA", label: "DIA" },
          { value: "EIA", label: "EIA" },
        ]}
      />
    );
    const select = screen.getByRole("combobox", { name: "Instrumento" });
    fireEvent.change(select, { target: { value: "EIA" } });
    expect(onChange).toHaveBeenCalled();
    expect(within(select).getAllByRole("option")).toHaveLength(2);
  });
});

describe("Stat", () => {
  it("shows a labelled value with its hint", () => {
    render(<Stat label="Proyectos" value="29.368" hint="desde 1994" />);
    const stat = screen.getByRole("group", { name: "Proyectos" });
    expect(stat).toHaveTextContent("29.368");
    expect(stat).toHaveTextContent("desde 1994");
  });
});

describe("Nav without reloads", () => {
  it("hands a plain click to onNavigate instead of following the link", () => {
    const onNavigate = vi.fn();
    render(
      <Nav
        label="Pantallas"
        current="map"
        onNavigate={onNavigate}
        items={[{ id: "list", label: "Lista", href: "?screen=list" }]}
      />
    );
    const link = screen.getByRole("link", { name: "Lista" });
    const plain = fireEvent.click(link);
    expect(plain).toBe(false); // default prevented: no reload
    expect(onNavigate).toHaveBeenCalledWith("list");
  });

  it("leaves a modified click (new tab) to the browser", () => {
    const onNavigate = vi.fn();
    render(
      <Nav
        label="Pantallas"
        current="map"
        onNavigate={onNavigate}
        items={[{ id: "list", label: "Lista", href: "?screen=list" }]}
      />
    );
    fireEvent.click(screen.getByRole("link", { name: "Lista" }), { metaKey: true });
    expect(onNavigate).not.toHaveBeenCalled();
  });
});

describe("SplitView", () => {
  it("puts a panel beside the content only when there is one", () => {
    const { rerender } = render(<SplitView panel={undefined}>lista</SplitView>);
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
    rerender(<SplitView panel={<Panel title="Detalle">uno</Panel>}>lista</SplitView>);
    expect(screen.getByRole("complementary", { name: "Detalle" })).toBeInTheDocument();
    expect(screen.getByText("lista")).toBeInTheDocument();
  });
});

describe("ThemeToggle", () => {
  it("cycles system → light → dark, sets <html data-theme> and remembers it", () => {
    localStorage.clear();
    delete document.documentElement.dataset.theme;
    render(<ThemeToggle />);
    const button = screen.getByRole("button", { name: /Tema: sistema/ });
    fireEvent.click(button);
    expect(document.documentElement.dataset.theme).toBe("light");
    fireEvent.click(button);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("hif-theme")).toBe("dark");
    fireEvent.click(button);
    expect(document.documentElement.dataset.theme).toBeUndefined();
    expect(screen.getByRole("button", { name: /Tema: sistema/ })).toBeInTheDocument();
  });
});

describe("review fixes", () => {
  it("AppShell leaves no panel column for a null or false panel", () => {
    const { container, rerender } = render(
      <AppShell brand="P" panel={null}>
        x
      </AppShell>
    );
    expect(container.querySelector(".hif-shell")).toHaveAttribute("data-panel", "false");
    rerender(
      <AppShell brand="P" panel={false}>
        x
      </AppShell>
    );
    expect(container.querySelector(".hif-shell")).toHaveAttribute("data-panel", "false");
  });

  it("Table does not open the row when a control inside it is used", () => {
    const onRowClick = vi.fn();
    const onButton = vi.fn();
    render(
      <Table
        caption="T"
        columns={[
          {
            key: "a",
            header: "A",
            render: (r: Row) => (
              <button type="button" onClick={onButton}>
                {r.name}
              </button>
            ),
          },
        ]}
        rows={rows}
        rowKey={(r) => r.id}
        onRowClick={onRowClick}
      />
    );
    const button = screen.getByRole("button", { name: "Línea Kimal" });
    fireEvent.click(button);
    fireEvent.keyDown(button, { key: "Enter" });
    expect(onButton).toHaveBeenCalledTimes(1);
    expect(onRowClick).not.toHaveBeenCalled();
  });

  it("Table opens a focused row with Space too", () => {
    const onRowClick = vi.fn();
    render(
      <Table
        caption="T"
        columns={[{ key: "a", header: "A", render: (r: Row) => r.name }]}
        rows={rows}
        rowKey={(r) => r.id}
        onRowClick={onRowClick}
      />
    );
    fireEvent.keyDown(screen.getByRole("row", { name: /Línea Kimal/ }), { key: " " });
    expect(onRowClick).toHaveBeenCalledWith(rows[1]);
  });

  it("ThemeToggle still renders when storage throws", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("blocked", "SecurityError");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("full", "QuotaExceededError");
    });
    render(<ThemeToggle />);
    const button = screen.getByRole("button", { name: /Tema: sistema/ });
    fireEvent.click(button);
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("restoreTheme applies the stored theme before the first render", () => {
    localStorage.setItem("hif-theme", "dark");
    delete document.documentElement.dataset.theme;
    restoreTheme();
    expect(document.documentElement.dataset.theme).toBe("dark");
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  });
});
