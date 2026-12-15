"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { sld, type Page } from "./sld";

const PAGE = 100;

/** A v2 list read page by page as the reader scrolls (keyset cursor). */
export function useInfiniteList<T, R = T>(key: unknown[], path: string, map: (row: T) => R, enabled = true) {
  const query = useInfiniteQuery({
    queryKey: key,
    enabled,
    initialPageParam: "",
    queryFn: ({ pageParam }) => {
      const params = new URLSearchParams({ limit: String(PAGE), ...(pageParam ? { cursor: pageParam } : {}) });
      return sld<Page<T>>(`${path}${path.includes("?") ? "&" : "?"}${params.toString()}`);
    },
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const items = query.data?.pages.flatMap((p) => p.items.map(map)) ?? [];
  return {
    items,
    isLoading: query.isLoading,
    hasMore: Boolean(query.hasNextPage),
    loadMore: () => void (query.isFetchingNextPage || query.fetchNextPage()),
  };
}
