import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { Button, EmptyState, Notice, Skeleton } from "../ui";

interface Props<T> {
  query: UseQueryResult<T>;
  children: (data: T) => ReactNode;
  /** When the data counts as empty; then `empty` shows instead of `children`. */
  isEmpty?: (data: T) => boolean;
  empty?: ReactNode;
  loading?: ReactNode;
  /** The title of the error notice; the error's own message is its body. */
  errorTitle?: string;
}

function messageOf(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

/**
 * Renders a query's four states, each distinct (frontend rule 2): loading, error with a retry,
 * empty, and data. A failed request never renders as an empty list.
 */
export function QueryView<T>({
  query,
  children,
  isEmpty,
  empty = <EmptyState title="Nothing here yet" />,
  loading = <Skeleton />,
  errorTitle = "Could not load this",
}: Props<T>) {
  switch (query.status) {
    case "pending":
      return loading;
    case "error":
      return (
        <Notice tone="danger" title={errorTitle}>
          <p>{messageOf(query.error)}</p>
          <Button
            size="sm"
            variant="ghost"
            loading={query.isFetching}
            onClick={() => void query.refetch()}
          >
            Try again
          </Button>
        </Notice>
      );
    case "success":
      return isEmpty?.(query.data) === true ? empty : children(query.data);
  }
}
