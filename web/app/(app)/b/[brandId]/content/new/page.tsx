"use client";

import { useParams } from "next/navigation";

import { ContentCreateForm } from "@/features/content";

export default function NewContentPage() {
  const { brandId } = useParams<{ brandId: string }>();

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">New content</h1>
        <p className="text-sm text-muted-foreground">
          Starts as a draft — you&apos;ll write the body and attach media next.
        </p>
      </div>
      <ContentCreateForm brandId={brandId} />
    </main>
  );
}
