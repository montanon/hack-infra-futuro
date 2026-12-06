import { render, type RenderResult } from "@testing-library/react";
import type { ReactElement } from "react";

import { createQueryClient } from "../query/client";
import { QueryProvider } from "../query/QueryProvider";

/** Render inside a fresh QueryClient with retries off, so each test starts with an empty cache. */
export function renderWithQuery(ui: ReactElement): RenderResult & {
  client: ReturnType<typeof createQueryClient>;
} {
  const client = createQueryClient({ retry: false });
  return { ...render(<QueryProvider client={client}>{ui}</QueryProvider>), client };
}
