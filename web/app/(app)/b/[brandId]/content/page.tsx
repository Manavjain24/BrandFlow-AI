"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import { ContentList } from "@/features/content";

export default function ContentListPage() {
  const { brandId } = useParams<{ brandId: string }>();

  return (
    <main className="flex flex-1 flex-col gap-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Content</h1>
          <p className="text-sm text-muted-foreground">
            Every piece, from draft to published.
          </p>
        </div>
        <Button nativeButton={false} render={<Link href={`/b/${brandId}/content/new`} />}>
          New content
        </Button>
      </div>
      <ContentList brandId={brandId} />
    </main>
  );
}
