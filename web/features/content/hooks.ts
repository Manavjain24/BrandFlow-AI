"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import * as contentApi from "./api";
import type { ContentListFilters, ContentUpdatePayload } from "./api";

export function useContentList(brandId: string, filters: ContentListFilters) {
  return useQuery({
    queryKey: ["brands", brandId, "content", filters],
    queryFn: () => contentApi.fetchContentList(brandId, filters),
  });
}

export function useContent(contentId: string) {
  return useQuery({
    queryKey: ["content", contentId],
    queryFn: () => contentApi.fetchContent(contentId),
  });
}

function useInvalidateContent(brandId: string) {
  const queryClient = useQueryClient();
  return (contentId?: string) => {
    void queryClient.invalidateQueries({ queryKey: ["brands", brandId, "content"] });
    if (contentId) {
      void queryClient.invalidateQueries({ queryKey: ["content", contentId] });
    }
  };
}

export function useCreateContent(brandId: string) {
  const invalidate = useInvalidateContent(brandId);
  const router = useRouter();
  return useMutation({
    mutationFn: (payload: contentApi.ContentCreatePayload) =>
      contentApi.createContent(brandId, payload),
    onSuccess: (content) => {
      invalidate();
      router.push(`/b/${brandId}/content/${content.id}`);
    },
  });
}

export function useUpdateContent(brandId: string, contentId: string) {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateContent(brandId);
  return useMutation({
    mutationFn: (payload: ContentUpdatePayload) => contentApi.updateContent(contentId, payload),
    onSuccess: (content) => {
      queryClient.setQueryData(["content", contentId], content);
      invalidate();
    },
  });
}

export function useDeleteContent(brandId: string) {
  const invalidate = useInvalidateContent(brandId);
  const router = useRouter();
  return useMutation({
    mutationFn: (contentId: string) => contentApi.deleteContent(contentId),
    onSuccess: () => {
      invalidate();
      router.push(`/b/${brandId}/content`);
    },
  });
}

export function useSetAssignees(brandId: string, contentId: string) {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateContent(brandId);
  return useMutation({
    mutationFn: (userIds: string[]) => contentApi.setAssignees(contentId, userIds),
    onSuccess: (content) => {
      queryClient.setQueryData(["content", contentId], content);
      invalidate();
    },
  });
}

export function useUploadAttachment(brandId: string, contentId: string) {
  const invalidate = useInvalidateContent(brandId);
  return useMutation({
    mutationFn: (file: File) => contentApi.uploadAttachment(contentId, file),
    onSuccess: () => invalidate(contentId),
  });
}

export function useDeleteAttachment(brandId: string, contentId: string) {
  const invalidate = useInvalidateContent(brandId);
  return useMutation({
    mutationFn: (attachmentId: string) => contentApi.deleteAttachment(contentId, attachmentId),
    onSuccess: () => invalidate(contentId),
  });
}
