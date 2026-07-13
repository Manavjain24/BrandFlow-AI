"use client";

import { useParams } from "next/navigation";

import { TeamPanel, useBrand } from "@/features/brand";

export default function BrandTeamPage() {
  const { brandId } = useParams<{ brandId: string }>();
  const { data: brand } = useBrand(brandId);

  if (!brand) return null; // layout renders loading/error states

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Team</h1>
        <p className="text-sm text-muted-foreground">
          Who can draft, review, and manage {brand.name}.
        </p>
      </div>
      <TeamPanel brandId={brandId} myRole={brand.my_role} />
    </main>
  );
}
