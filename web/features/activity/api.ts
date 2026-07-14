import { getJson } from "@/lib/api-client";

export interface ActivityLogRow {
  id: number;
  actor_id: string | null;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ActivityList {
  items: ActivityLogRow[];
  next_cursor: number | null;
}

export interface ActivityFilters {
  action?: string;
  cursor?: number;
}

export function fetchActivity(brandId: string, filters: ActivityFilters) {
  const params = new URLSearchParams();
  if (filters.action) params.set("action", filters.action);
  if (filters.cursor) params.set("cursor", String(filters.cursor));
  params.set("limit", "30");
  return getJson<ActivityList>(`/api/v1/brands/${brandId}/activity?${params}`);
}
