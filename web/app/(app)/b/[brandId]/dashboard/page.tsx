"use client";

import { useParams } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { useBrand } from "@/features/brand";
import { BrandDashboard } from "@/features/dashboard";

export default function BrandDashboardPage() {
  const { brandId } = useParams<{ brandId: string }>();
  const { data: brand } = useBrand(brandId);

  if (!brand) return null; // layout renders loading/error states

  return (
    <main className="flex flex-1 flex-col gap-6 p-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">{brand.name}</h1>
        <Badge variant="secondary">{brand.industry}</Badge>
        <Badge variant="outline">you: {brand.my_role}</Badge>
      </div>
      <BrandDashboard brandId={brand.id} />
    </main>
  );
}
