import { getJson } from "@/lib/api-client";
import type { BrandRole } from "@/features/brand";
import type { ContentSummary } from "@/features/content";

export interface Dashboard {
  my_role: BrandRole;
  pending_count: number;
  pending_approvals: ContentSummary[];
  escalations: ContentSummary[];
  revision_requests: ContentSummary[];
  my_work: ContentSummary[];
  avg_approval_time_hours: number | null;
  active_trends: ContentSummary[];
  recent_published: ContentSummary[];
  reviewed_count: number;
  brand_score: number | null;
  originality_score: number | null;
}

export const fetchDashboard = (brandId: string) =>
  getJson<Dashboard>(`/api/v1/brands/${brandId}/dashboard`);
