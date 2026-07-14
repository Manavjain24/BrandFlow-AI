import { getJson } from "@/lib/api-client";

export interface Bottleneck {
  approver_name: string;
  decisions: number;
  avg_time_in_review_hours: number;
}

export interface WaitingItem {
  content_id: string;
  title: string;
  waiting_hours: number;
}

export interface RevisionBucket {
  label: string;
  items: number;
}

export interface Analytics {
  period_days: number;
  approvals_count: number;
  avg_approval_time_hours: number | null;
  bottlenecks: Bottleneck[];
  longest_waiting: WaitingItem[];
  revision_sample: number;
  revision_avg: number | null;
  revision_distribution: RevisionBucket[];
  published_count: number;
  publishing_speed_hours: number | null;
  trend_published: number;
  trend_on_time: number;
  trend_on_time_rate: number | null;
}

export type AnalyticsPeriod = 7 | 30 | 90;

export const fetchAnalytics = (brandId: string, period: AnalyticsPeriod) =>
  getJson<Analytics>(`/api/v1/brands/${brandId}/analytics?period=${period}`);
