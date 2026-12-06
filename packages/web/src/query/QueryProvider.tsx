import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import { createQueryClient } from "./client";

interface Props {
  children: ReactNode;
  /** Tests pass their own client; the app gets one per mount. */
  client?: QueryClient;
}

export function QueryProvider({ children, client }: Props) {
  const [owned] = useState(() => client ?? createQueryClient());
  return <QueryClientProvider client={owned}>{children}</QueryClientProvider>;
}
