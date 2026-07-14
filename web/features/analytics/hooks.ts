"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchAnalytics, type AnalyticsPeriod } from "./api";

export function useAnalytics(brandId: string, period: AnalyticsPeriod) {
  return useQuery({
    queryKey: ["brands", brandId, "analytics", period],
    queryFn: () => fetchAnalytics(brandId, period),
  });
}
