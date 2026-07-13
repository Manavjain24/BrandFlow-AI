"use client";

import { BrandForm, useCreateBrand } from "@/features/brand";

export default function NewBrandPage() {
  const createBrand = useCreateBrand();

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Create your brand</h1>
        <p className="text-sm text-muted-foreground">
          Four fields to get started — the rest of the profile is optional and helps the AI
          review protect your brand voice. You can fill it in any time.
        </p>
      </div>
      <BrandForm
        submitLabel="Create brand"
        pendingLabel="Creating…"
        isPending={createBrand.isPending}
        errorMessage={createBrand.error?.message}
        onSubmit={(values) => createBrand.mutate(values)}
      />
    </main>
  );
}
