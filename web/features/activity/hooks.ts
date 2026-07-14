"use client";

import { useInfiniteQuery } from "@tanstack/react-query";

import { fetchActivity } from "./api";

export function useActivity(brandId: string, action: string | undefined) {
  return useInfiniteQuery({
    queryKey: ["brands", brandId, "activity", action ?? "all"],
    queryFn: ({ pageParam }) =>
      fetchActivity(brandId, { action, cursor: pageParam ?? undefined }),
    initialPageParam: undefined as number | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}
