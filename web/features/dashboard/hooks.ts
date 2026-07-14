"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchDashboard } from "./api";

export function useDashboard(brandId: string) {
  return useQuery({
    queryKey: ["brands", brandId, "dashboard"],
    queryFn: () => fetchDashboard(brandId),
    // Manager surface is time-sensitive (queue, escalations).
    refetchInterval: 60_000,
  });
}
