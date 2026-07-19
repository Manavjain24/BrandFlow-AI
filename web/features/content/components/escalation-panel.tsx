"use client";

import { Hourglass } from "lucide-react";
import Link from "next/link";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import { useEscalations } from "../hooks";
import { CountdownBadge } from "./countdown-badge";

/** Dashboard alert panel for trend content nearing expiry (FR-TREND-4). */
export function EscalationPanel({ brandId }: { brandId: string }) {
  const { data, isPending, isError } = useEscalations(brandId);

  if (isPending) return <Skeleton className="h-24 w-full" aria-hidden />;
  if (isError) return null;
  if (data.length === 0) return null;

  return (
    <Card className="border-amber-500/60">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Hourglass aria-hidden className="size-4 text-amber-600" /> Trend deadlines need
          attention
        </CardTitle>
        <CardDescription>
          {data.length} trend {data.length === 1 ? "piece is" : "pieces are"} unresolved within 24
          hours of expiry.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="flex flex-col divide-y">
          {data.map((item) => (
            <li key={item.id}>
              <Link
                href={`/b/${brandId}/content/${item.id}`}
                className="flex flex-wrap items-center gap-3 py-2 hover:bg-muted/40"
              >
                <span className="min-w-40 flex-1 text-sm font-medium">{item.title}</span>
                <span className="text-xs text-muted-foreground">
                  {item.status.replace("_", " ")}
                </span>
                {item.expiry_at ? <CountdownBadge expiryAt={item.expiry_at} /> : null}
              </Link>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
