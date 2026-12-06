// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useMutation, useQuery, useQueryClient } from "@hif/web/query";

import {
  isFollowingCase,
  listNotices,
  markAllNoticesRead,
  markNoticeRead,
  setFollowingCase,
  syncProfile,
  unreadCount,
} from "@/api/client";

export type { Notice } from "@/api/client";

const POLL_MS = 30_000;
const KEY = ["notifications"] as const;

/** Once per page load: the API creates or refreshes the caller's profile (HIF-117). */
export function useProfileSync() {
  return useQuery({
    queryKey: ["me", "profile"],
    // react-query refuses undefined data, and the sync resolves with nothing: cache "synced".
    queryFn: async () => {
      await syncProfile();
      return true as const;
    },
    staleTime: Infinity,
    retry: false,
    // Once per load, even after a failure: every other route syncs the profile anyway.
    refetchOnWindowFocus: false,
    refetchOnMount: false,
  });
}

/** Polled every 30 s while the tab is visible (react-query pauses intervals in a hidden tab). */
export function useUnreadCount() {
  return useQuery({ queryKey: [...KEY, "unread"], queryFn: unreadCount, refetchInterval: POLL_MS });
}

export const noticesQuery = queryOptions({
  queryKey: [...KEY, "list"],
  queryFn: () => listNotices(),
});

export function useNotices(enabled: boolean) {
  return useQuery({ ...noticesQuery, enabled });
}

export function useMarkRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => markNoticeRead(id),
    onSettled: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export function useMarkAllRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: markAllNoticesRead,
    onSettled: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export function useFollow(caseId: number) {
  const client = useQueryClient();
  const queryKey = ["follow", caseId];
  const state = useQuery({ queryKey, queryFn: () => isFollowingCase(caseId) });
  const toggle = useMutation({
    mutationFn: (following: boolean) => setFollowingCase(caseId, following),
    onSettled: () => client.invalidateQueries({ queryKey }),
  });
  return { state, toggle };
}
