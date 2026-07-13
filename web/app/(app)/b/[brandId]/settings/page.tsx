"use client";

import { useParams } from "next/navigation";

import { BrandForm, useBrand, useUpdateBrand, type Brand, type BrandFormInput } from "@/features/brand";

function toFormValues(brand: Brand): BrandFormInput {
  return {
    name: brand.name,
    industry: brand.industry,
    target_audience: brand.target_audience,
    tone_of_voice: brand.tone_of_voice,
    mission: brand.mission,
    vision: brand.vision,
    personality: brand.personality,
    guidelines: brand.guidelines,
    positioning: brand.positioning,
    usp: brand.usp,
    competitors: brand.competitors,
    products: brand.products,
    services: brand.services,
    forbidden_words: brand.forbidden_words,
    preferred_ctas: brand.preferred_ctas,
  };
}

export default function BrandSettingsPage() {
  const { brandId } = useParams<{ brandId: string }>();
  const { data: brand } = useBrand(brandId);
  const updateBrand = useUpdateBrand(brandId);

  if (!brand) return null; // layout renders loading/error states

  const canEdit = brand.my_role === "admin" || brand.my_role === "manager";

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Brand settings</h1>
        <p className="text-sm text-muted-foreground">
          {brand.completed_fields} of {brand.total_fields} profile fields completed — nothing here
          is required, but a richer profile makes the AI brand review sharper.
        </p>
        {!canEdit ? (
          <p className="mt-1 text-sm text-muted-foreground">
            You have view-only access; managers and admins can edit the profile.
          </p>
        ) : null}
      </div>
      <BrandForm
        key={brand.updated_at}
        defaultValues={toFormValues(brand)}
        submitLabel="Save changes"
        pendingLabel="Saving…"
        isPending={updateBrand.isPending}
        errorMessage={updateBrand.error?.message}
        successMessage={updateBrand.isSuccess ? "Saved." : undefined}
        readOnly={!canEdit}
        onSubmit={(values) => updateBrand.mutate(values)}
      />
    </main>
  );
}
