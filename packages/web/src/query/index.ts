// The data layer both apps share (ADR-0021): TanStack Query, called only from a feature's data code.
export { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
export type { QueryClient } from "@tanstack/react-query";
export type { UseQueryResult } from "@tanstack/react-query";
export { createQueryClient } from "./client";
export { QueryProvider } from "./QueryProvider";
export { QueryView } from "./QueryView";
