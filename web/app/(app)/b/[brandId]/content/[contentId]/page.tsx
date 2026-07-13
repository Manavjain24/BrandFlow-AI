"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { Skeleton } from "@/components/ui/skeleton";
import { ContentEditor, useContent } from "@/features/content";

export default function ContentDetailPage() {
  const { brandId, contentId } = useParams<{ brandId: string; contentId: string }>();
  const { data: content, isPending, isError } = useContent(contentId);

  if (isPending) {
    return (
      <main className="flex flex-1 flex-col gap-4 p-6" aria-busy="true">
        <Skeleton className="h-8 w-72" />
        <Skeleton className="h-64 w-full" />
      </main>
    );
  }

  if (isError || !content) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-3 p-6">
        <h1 className="text-lg font-semibold">Content not found</h1>
        <p className="text-sm text-muted-foreground">
          It may have been deleted, or you may not have access.
        </p>
        <Link className="text-sm underline underline-offset-4" href={`/b/${brandId}/content`}>
          Back to content
        </Link>
      </main>
    );
  }

  return (
    <main className="flex flex-1 flex-col gap-6 p-6">
      <ContentEditor brandId={brandId} content={content} />
    </main>
  );
}
