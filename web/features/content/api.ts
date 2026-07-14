import { deleteRequest, getJson, patchJson, postForm, postJson, putJson } from "@/lib/api-client";

export type ContentType = "evergreen" | "campaign" | "trend";
export type ContentStatus =
  | "draft"
  | "in_review"
  | "revision_requested"
  | "approved"
  | "scheduled"
  | "published"
  | "rejected";

export interface Assignee {
  user_id: string;
  name: string;
}

export interface Attachment {
  id: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  url: string;
  created_at: string;
}

export interface ContentSummary {
  id: string;
  title: string;
  content_type: ContentType;
  status: ContentStatus;
  channel: string | null;
  expiry_at: string | null;
  updated_at: string;
  created_at: string;
  author_name: string;
  assignees: Assignee[];
  priority_score: number;
  is_escalated: boolean;
  is_expired: boolean;
}

export interface ContentDetail extends ContentSummary {
  body: string;
  scheduled_for: string | null;
  published_at: string | null;
  created_by: string;
  attachments: Attachment[];
  can_edit: boolean;
  can_delete: boolean;
  available_transitions: ContentStatus[];
}

export interface ApprovalEvent {
  id: number;
  actor_name: string;
  from_status: ContentStatus;
  to_status: ContentStatus;
  note: string | null;
  created_at: string;
}

export interface VersionSummary {
  id: string;
  version_number: number;
  title: string;
  created_by_name: string;
  created_at: string;
}

export interface VersionDetail extends VersionSummary {
  body: string;
  attachments_manifest: { file_name: string }[];
}

export interface Comment {
  id: string;
  author_id: string;
  author_name: string;
  body: string;
  created_at: string;
}

export type AIReviewStatus = "pending" | "complete" | "failed";

export interface AIReviewScores {
  brand_consistency: number | null;
  originality: number | null;
  tone_match: number | null;
  readability: number | null;
  cta_quality: number | null;
  audience_match: number | null;
}

export interface AIReviewFinding {
  type: string;
  value?: string;
  message: string;
  severity: string;
  source: string;
}

export interface AIReview {
  id: string;
  content_version_id: string;
  status: AIReviewStatus;
  scores: AIReviewScores;
  findings: AIReviewFinding[];
  suggestions: string[];
  model: string | null;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface TransitionPayload {
  to_status: ContentStatus;
  note?: string;
  scheduled_for?: string;
}

export interface ContentList {
  items: ContentSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface ContentListFilters {
  status?: ContentStatus;
  type?: ContentType;
  assignedToMe?: boolean;
  sort?: "priority" | "updated" | "created" | "expiry";
  includeExpired?: boolean;
  offset?: number;
}

export interface ContentCreatePayload {
  title: string;
  body?: string;
  content_type: ContentType;
  channel?: string | null;
  expiry_at?: string | null;
}

export type ContentUpdatePayload = Partial<ContentCreatePayload>;

const PAGE_SIZE = 20;

export function fetchContentList(brandId: string, filters: ContentListFilters) {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.type) params.set("type", filters.type);
  if (filters.assignedToMe) params.set("assigned_to_me", "true");
  if (filters.sort) params.set("sort", filters.sort);
  if (filters.includeExpired) params.set("include_expired", "true");
  params.set("limit", String(PAGE_SIZE));
  params.set("offset", String(filters.offset ?? 0));
  return getJson<ContentList>(`/api/v1/brands/${brandId}/content?${params}`);
}

export const fetchEscalations = (brandId: string) =>
  getJson<ContentSummary[]>(`/api/v1/brands/${brandId}/content/escalations`);

export const createContent = (brandId: string, payload: ContentCreatePayload) =>
  postJson<ContentDetail>(`/api/v1/brands/${brandId}/content`, payload);

export const fetchContent = (contentId: string) =>
  getJson<ContentDetail>(`/api/v1/content/${contentId}`);

export const updateContent = (contentId: string, payload: ContentUpdatePayload) =>
  patchJson<ContentDetail>(`/api/v1/content/${contentId}`, payload);

export const deleteContent = (contentId: string) => deleteRequest(`/api/v1/content/${contentId}`);

export const setAssignees = (contentId: string, userIds: string[]) =>
  putJson<ContentDetail>(`/api/v1/content/${contentId}/assignees`, { user_ids: userIds });

export function uploadAttachment(contentId: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  return postForm<Attachment>(`/api/v1/content/${contentId}/attachments`, form);
}

export const deleteAttachment = (contentId: string, attachmentId: string) =>
  deleteRequest(`/api/v1/content/${contentId}/attachments/${attachmentId}`);

export const transitionContent = (contentId: string, payload: TransitionPayload) =>
  postJson<ContentDetail>(`/api/v1/content/${contentId}/transitions`, payload);

export const fetchEvents = (contentId: string) =>
  getJson<ApprovalEvent[]>(`/api/v1/content/${contentId}/events`);

export const fetchVersions = (contentId: string) =>
  getJson<VersionSummary[]>(`/api/v1/content/${contentId}/versions`);

export const fetchVersion = (contentId: string, versionId: string) =>
  getJson<VersionDetail>(`/api/v1/content/${contentId}/versions/${versionId}`);

export const fetchComments = (contentId: string) =>
  getJson<Comment[]>(`/api/v1/content/${contentId}/comments`);

export const addComment = (contentId: string, body: string) =>
  postJson<Comment>(`/api/v1/content/${contentId}/comments`, { body });

export const fetchAIReview = (contentId: string) =>
  getJson<AIReview>(`/api/v1/content/${contentId}/ai-review`);

export const retryAIReview = (contentId: string) =>
  postJson<AIReview>(`/api/v1/content/${contentId}/ai-review/retry`);
