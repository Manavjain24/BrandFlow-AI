"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth";
import { rememberBrand, useBrand } from "@/features/brand";

const BASE_TABS = [
  ["dashboard", "Dashboard"],
  ["content", "Content"],
  ["analytics", "Analytics"],
  ["team", "Team"],
  ["settings", "Settings"],
] as const;

// Activity log is manager/admin only (FR-LOG-2).
const MANAGER_TAB = ["activity", "Activity"] as const;

/** Brand-scoped shell: everything below /b/[brandId] belongs to one brand. */
export default function BrandLayout({ children }: { children: ReactNode }) {
  const { brandId } = useParams<{ brandId: string }>();
  const pathname = usePathname();
  const { user } = useAuth();
  const { data: brand, isPending, isError } = useBrand(brandId);

  useEffect(() => {
    if (brand && user) rememberBrand(user.id, brand.id);
  }, [brand, user]);

  if (isPending) {
    return (
      <div className="flex flex-1 flex-col gap-4 p-6" aria-busy="true">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (isError || !brand) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-3 p-6">
        <h1 className="text-lg font-semibold">Brand not found</h1>
        <p className="text-sm text-muted-foreground">
          It may have been removed, or you may not have access.
        </p>
        <Link className="text-sm underline underline-offset-4" href="/dashboard">
          Back to my brands
        </Link>
      </main>
    );
  }

  const isManager = brand.my_role === "admin" || brand.my_role === "manager";
  const tabs = isManager ? [...BASE_TABS, MANAGER_TAB] : BASE_TABS;

  return (
    <div className="flex flex-1 flex-col">
      <nav aria-label="Brand sections" className="border-b px-6">
        <ul className="flex gap-1">
          {tabs.map(([segment, label]) => {
            const href = `/b/${brandId}/${segment}`;
            const active = pathname.startsWith(href);
            return (
              <li key={segment}>
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={`inline-block border-b-2 px-3 py-2.5 text-sm ${
                    active
                      ? "border-primary font-medium text-foreground"
                      : "border-transparent text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      {children}
    </div>
  );
}
