import type { KeyboardEvent, MouseEvent, ReactNode } from "react";

import { EmptyState } from "./EmptyState";

export interface Column<T> {
  key: string;
  header: ReactNode;
  render: (row: T) => ReactNode;
  /** Numbers read best aligned to the end. */
  align?: "start" | "end";
}

interface TableProps<T> {
  /** Names the table for screen readers; shown above it. */
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  /** Makes each row open something: by click, or Enter or Space when the row has focus. */
  onRowClick?: (row: T) => void;
  empty?: ReactNode;
}

const CONTROLS = "a, button, input, select, textarea, label, [role=button]";

/** Whether a click landed on an interactive element inside the row. */
function inControl(target: EventTarget, row: EventTarget) {
  if (!(target instanceof Element) || !(row instanceof Element)) return false;
  const control = target.closest(CONTROLS);
  return control !== null && row.contains(control);
}

/** Rows of records. With no rows it shows its empty state, never a bare header. */
export function Table<T>({ caption, columns, rows, rowKey, onRowClick, empty }: TableProps<T>) {
  if (rows.length === 0) return <>{empty ?? <EmptyState title="Sin resultados" />}</>;
  // Only the row's own click or key opens it: a link or button inside a cell keeps its action.
  const onClick = (event: MouseEvent, row: T) => {
    if (onRowClick && !inControl(event.target, event.currentTarget)) onRowClick(row);
  };
  const onKeyDown = (event: KeyboardEvent, row: T) => {
    if (event.target !== event.currentTarget || (event.key !== "Enter" && event.key !== " ")) {
      return;
    }
    event.preventDefault();
    onRowClick?.(row);
  };
  return (
    <div className="hif-table-wrap">
      <table className="hif-table">
        <caption className="hif-table__caption">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key} scope="col" data-align={column.align ?? "start"}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              data-actionable={onRowClick ? true : undefined}
              tabIndex={onRowClick ? 0 : undefined}
              onClick={
                onRowClick
                  ? (event) => {
                      onClick(event, row);
                    }
                  : undefined
              }
              onKeyDown={
                onRowClick
                  ? (event) => {
                      onKeyDown(event, row);
                    }
                  : undefined
              }
            >
              {columns.map((column) => (
                <td key={column.key} data-align={column.align ?? "start"}>
                  {column.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
