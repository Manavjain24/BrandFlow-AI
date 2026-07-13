import { deleteRequest, getJson, patchJson, postJson } from "@/lib/api-client";

import type { BrandFormInput } from "./schemas";

export type BrandRole = "admin" | "manager" | "creator";

export interface BrandSummary {
  id: string;
  name: string;
  industry: string;
  my_role: BrandRole;
}

export interface Brand extends BrandSummary {
  target_audience: string;
  tone_of_voice: string;
  mission: string | null;
  vision: string | null;
  personality: string | null;
  guidelines: string | null;
  positioning: string | null;
  usp: string | null;
  competitors: string[];
  products: string[];
  services: string[];
  forbidden_words: string[];
  preferred_ctas: string[];
  created_at: string;
  updated_at: string;
  completed_fields: number;
  total_fields: number;
}

export interface Member {
  user_id: string;
  name: string;
  email: string;
  role: BrandRole;
  joined_at: string;
}

export interface Invitation {
  id: string;
  email: string;
  role: BrandRole;
  status: string;
  created_at: string;
}

export interface InviteResult {
  attached_existing_user: boolean;
  member: Member | null;
  invitation: Invitation | null;
}

export const fetchMyBrands = () => getJson<BrandSummary[]>("/api/v1/brands");
export const fetchBrand = (brandId: string) => getJson<Brand>(`/api/v1/brands/${brandId}`);
export const createBrand = (input: BrandFormInput) => postJson<Brand>("/api/v1/brands", input);
export const updateBrand = (brandId: string, input: BrandFormInput) =>
  patchJson<Brand>(`/api/v1/brands/${brandId}`, input);

export const fetchMembers = (brandId: string) =>
  getJson<Member[]>(`/api/v1/brands/${brandId}/members`);
export const inviteMember = (brandId: string, email: string, role: BrandRole) =>
  postJson<InviteResult>(`/api/v1/brands/${brandId}/members`, { email, role });
export const changeMemberRole = (brandId: string, userId: string, role: BrandRole) =>
  patchJson<Member>(`/api/v1/brands/${brandId}/members/${userId}`, { role });
export const removeMember = (brandId: string, userId: string) =>
  deleteRequest(`/api/v1/brands/${brandId}/members/${userId}`);

export const fetchInvitations = (brandId: string) =>
  getJson<Invitation[]>(`/api/v1/brands/${brandId}/invitations`);
export const revokeInvitation = (brandId: string, invitationId: string) =>
  deleteRequest(`/api/v1/brands/${brandId}/invitations/${invitationId}`);
