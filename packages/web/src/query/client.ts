import { QueryClient } from "@tanstack/react-query";

interface Options {
  /** Tests turn retries off so an error state shows at once. */
  retry?: number | false;
}

/**
 * The one QueryClient setup both apps use (ADR-0020): data stays fresh for 30 s, failed reads
 * retry twice with backoff, and a tab regaining focus refetches what went stale.
 */
export function createQueryClient({ retry = 2 }: Options = {}) {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: 30_000, retry, refetchOnWindowFocus: true },
      mutations: { retry: false },
    },
  });
}
