"use client";

import { useParams } from "next/navigation";

import { AnalyticsView } from "@/features/analytics";
import { useBrand } from "@/features/brand";

export default function BrandAnalyticsPage() {
  const { brandId } = useParams<{ brandId: string }>();
  const { data: brand } = useBrand(brandId);

  if (!brand) return null; // layout renders loading/error states

  return (
    <main className="flex flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
        <p className="text-sm text-muted-foreground">
          How fast {brand.name} moves content from draft to published — and where it gets stuck.
        </p>
      </div>
      <AnalyticsView brandId={brandId} />
    </main>
  );
}
