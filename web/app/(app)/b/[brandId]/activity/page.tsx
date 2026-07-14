"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { ActivityLog } from "@/features/activity";
import { useBrand } from "@/features/brand";

export default function BrandActivityPage() {
  const { brandId } = useParams<{ brandId: string }>();
  const { data: brand } = useBrand(brandId);

  if (!brand) return null; // layout renders loading/error states

  // Activity is manager/admin only (FR-LOG-2); creators land here only by URL.
  if (brand.my_role === "creator") {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-3 p-6">
        <h1 className="text-lg font-semibold">Activity log is restricted</h1>
        <p className="text-sm text-muted-foreground">
          Only managers and admins can view the brand activity log.
        </p>
        <Link className="text-sm underline underline-offset-4" href={`/b/${brandId}/dashboard`}>
          Back to dashboard
        </Link>
      </main>
    );
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Activity log</h1>
        <p className="text-sm text-muted-foreground">
          Every action taken on {brand.name} — approvals, edits, comments, and more.
        </p>
      </div>
      <ActivityLog brandId={brandId} />
    </main>
  );
}
