"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { useAuth } from "@/features/auth";

import * as contentApi from "./api";
import type { Comment, ContentListFilters, ContentUpdatePayload, TransitionPayload } from "./api";

export function useContentList(brandId: string, filters: ContentListFilters) {
  return useQuery({
    queryKey: ["brands", brandId, "content", filters],
    queryFn: () => contentApi.fetchContentList(brandId, filters),
  });
}

export function useEscalations(brandId: string) {
  return useQuery({
    queryKey: ["brands", brandId, "escalations"],
    queryFn: () => contentApi.fetchEscalations(brandId),
    // Escalation is time-sensitive — refresh periodically while viewing.
    refetchInterval: 60_000,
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

// ---------------------------------------------------------------- workflow (M6)

/** Server-confirmed on purpose (NFR-6): an optimistic "Approved" would lie
 * about the core domain if the server refused it. */
export function useTransition(brandId: string, contentId: string) {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateContent(brandId);
  return useMutation({
    mutationFn: (payload: TransitionPayload) => contentApi.transitionContent(contentId, payload),
    onSuccess: (content) => {
      queryClient.setQueryData(["content", contentId], content);
      invalidate();
      void queryClient.invalidateQueries({ queryKey: ["content", contentId, "events"] });
      void queryClient.invalidateQueries({ queryKey: ["content", contentId, "versions"] });
    },
  });
}

export function useEvents(contentId: string) {
  return useQuery({
    queryKey: ["content", contentId, "events"],
    queryFn: () => contentApi.fetchEvents(contentId),
  });
}

export function useVersions(contentId: string) {
  return useQuery({
    queryKey: ["content", contentId, "versions"],
    queryFn: () => contentApi.fetchVersions(contentId),
  });
}

export function useVersion(contentId: string, versionId: string | null) {
  return useQuery({
    queryKey: ["content", contentId, "versions", versionId],
    queryFn: () => contentApi.fetchVersion(contentId, versionId as string),
    enabled: versionId !== null,
  });
}

export function useComments(contentId: string) {
  return useQuery({
    queryKey: ["content", contentId, "comments"],
    queryFn: () => contentApi.fetchComments(contentId),
  });
}

export function useAIReview(contentId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["content", contentId, "ai-review"],
    queryFn: () => contentApi.fetchAIReview(contentId),
    enabled,
    // A 404 (never reviewed) is expected before first submit — don't hammer it.
    retry: false,
  });
}

export function useRetryAIReview(contentId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => contentApi.retryAIReview(contentId),
    onSuccess: (review) => {
      queryClient.setQueryData(["content", contentId, "ai-review"], review);
    },
  });
}

/** Optimistic (NFR-6): the comment appears instantly and rolls back on error. */
export function useAddComment(contentId: string) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const key = ["content", contentId, "comments"];

  return useMutation({
    mutationFn: (body: string) => contentApi.addComment(contentId, body),
    onMutate: async (body) => {
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<Comment[]>(key);
      const optimistic: Comment = {
        id: `optimistic-${Date.now()}`,
        author_id: user?.id ?? "",
        author_name: user?.name ?? "You",
        body,
        created_at: new Date().toISOString(),
      };
      queryClient.setQueryData<Comment[]>(key, (current) => [...(current ?? []), optimistic]);
      return { previous };
    },
    onError: (_error, _body, context) => {
      if (context?.previous) queryClient.setQueryData(key, context.previous);
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: key });
    },
  });
}
