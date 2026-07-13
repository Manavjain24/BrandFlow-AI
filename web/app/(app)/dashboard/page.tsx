"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth";
import { lastBrandId, useMyBrands } from "@/features/brand";

/**
 * Brand resolver (FR-BRAND-5): sends the user to their last-used brand,
 * their first brand, or onboarding when they have none.
 */
export default function DashboardResolverPage() {
  const { data: brands, isPending, isError, refetch } = useMyBrands();
  const { user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!brands || !user) return;
    if (brands.length === 0) {
      router.replace("/brands/new");
      return;
    }
    const stored = lastBrandId(user.id);
    const target = brands.find((brand) => brand.id === stored) ?? brands[0];
    router.replace(`/b/${target.id}/dashboard`);
  }, [brands, user, router]);

  if (isError) {
    return (
      <main className="flex flex-1 items-center justify-center p-6">
        <p role="alert" className="text-sm text-destructive">
          Could not load your brands.{" "}
          <button className="underline" onClick={() => refetch()}>
            Retry
          </button>
        </p>
      </main>
    );
  }

  return (
    <main className="flex flex-1 flex-col gap-4 p-6" aria-busy={isPending}>
      <Skeleton className="h-8 w-64" />
      <Skeleton className="h-40 w-full" />
    </main>
  );
}
