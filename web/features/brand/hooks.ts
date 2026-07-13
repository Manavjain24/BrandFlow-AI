"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { useAuth } from "@/features/auth";

import * as brandApi from "./api";
import type { BrandRole } from "./api";
import type { BrandFormInput } from "./schemas";

// Keyed per user — accounts sharing a browser must not inherit each
// other's last-visited brand.
const lastBrandKey = (userId: string) => `brandflow:last-brand:${userId}`;

export function rememberBrand(userId: string, brandId: string): void {
  try {
    window.localStorage.setItem(lastBrandKey(userId), brandId);
  } catch {
    // Storage unavailable (private mode) — the first brand will be used.
  }
}

export function lastBrandId(userId: string): string | null {
  try {
    return window.localStorage.getItem(lastBrandKey(userId));
  } catch {
    return null;
  }
}

export function useMyBrands() {
  return useQuery({ queryKey: ["brands"], queryFn: brandApi.fetchMyBrands });
}

export function useBrand(brandId: string) {
  return useQuery({
    queryKey: ["brands", brandId],
    queryFn: () => brandApi.fetchBrand(brandId),
  });
}

export function useCreateBrand() {
  const queryClient = useQueryClient();
  const router = useRouter();
  const { user } = useAuth();
  return useMutation({
    mutationFn: (input: BrandFormInput) => brandApi.createBrand(input),
    onSuccess: (brand) => {
      void queryClient.invalidateQueries({ queryKey: ["brands"] });
      if (user) rememberBrand(user.id, brand.id);
      router.push(`/b/${brand.id}/dashboard`);
    },
  });
}

export function useUpdateBrand(brandId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: BrandFormInput) => brandApi.updateBrand(brandId, input),
    onSuccess: (brand) => {
      queryClient.setQueryData(["brands", brandId], brand);
      void queryClient.invalidateQueries({ queryKey: ["brands"] });
    },
  });
}

export function useMembers(brandId: string) {
  return useQuery({
    queryKey: ["brands", brandId, "members"],
    queryFn: () => brandApi.fetchMembers(brandId),
  });
}

export function useInvitations(brandId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["brands", brandId, "invitations"],
    queryFn: () => brandApi.fetchInvitations(brandId),
    enabled,
  });
}

function useTeamInvalidation(brandId: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["brands", brandId, "members"] });
    void queryClient.invalidateQueries({ queryKey: ["brands", brandId, "invitations"] });
  };
}

export function useInviteMember(brandId: string) {
  const invalidate = useTeamInvalidation(brandId);
  return useMutation({
    mutationFn: ({ email, role }: { email: string; role: BrandRole }) =>
      brandApi.inviteMember(brandId, email, role),
    onSuccess: invalidate,
  });
}

export function useChangeMemberRole(brandId: string) {
  const invalidate = useTeamInvalidation(brandId);
  return useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: BrandRole }) =>
      brandApi.changeMemberRole(brandId, userId, role),
    onSuccess: invalidate,
  });
}

export function useRemoveMember(brandId: string) {
  const invalidate = useTeamInvalidation(brandId);
  return useMutation({
    mutationFn: (userId: string) => brandApi.removeMember(brandId, userId),
    onSuccess: invalidate,
  });
}

export function useRevokeInvitation(brandId: string) {
  const invalidate = useTeamInvalidation(brandId);
  return useMutation({
    mutationFn: (invitationId: string) => brandApi.revokeInvitation(brandId, invitationId),
    onSuccess: invalidate,
  });
}
