"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";

import { useMyBrands } from "../hooks";

/** FR-BRAND-5: switch between all brands the user belongs to. */
export function BrandSwitcher() {
  const params = useParams<{ brandId?: string }>();
  const { data: brands, isPending } = useMyBrands();

  if (isPending) return <Skeleton className="h-8 w-36" aria-hidden />;
  if (!brands || brands.length === 0) return null;

  const active = brands.find((brand) => brand.id === params.brandId);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="outline" size="sm" />}>
        {active?.name ?? "Select brand"} <ChevronDown aria-hidden className="size-3.5" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start">
        {brands.map((brand) => (
          <DropdownMenuItem key={brand.id} render={<Link href={`/b/${brand.id}/dashboard`} />}>
            {brand.name}
            <span className="ml-2 text-xs text-muted-foreground">{brand.my_role}</span>
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem render={<Link href="/brands/new" />}>+ Create brand</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
