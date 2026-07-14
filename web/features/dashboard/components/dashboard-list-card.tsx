"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ContentSummary } from "@/features/content";
import { CountdownBadge, StatusBadge } from "@/features/content";

interface DashboardListCardProps {
  brandId: string;
  title: string;
  description?: string;
  items: ContentSummary[];
  emptyText: string;
  showCountdown?: boolean;
  highlight?: boolean;
}

/** Compact content list used across the dashboard sections (FR-DASH-1). */
export function DashboardListCard({
  brandId,
  title,
  description,
  items,
  emptyText,
  showCountdown = false,
  highlight = false,
}: DashboardListCardProps) {
  return (
    <Card className={highlight && items.length > 0 ? "border-amber-500/60" : undefined}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          {title}
          {items.length > 0 ? <Badge variant="secondary">{items.length}</Badge> : null}
        </CardTitle>
        {description ? <CardDescription>{description}</CardDescription> : null}
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-sm text-muted-foreground">{emptyText}</p>
        ) : (
          <ul className="flex flex-col divide-y">
            {items.map((item) => (
              <li key={item.id}>
                <Link
                  href={`/b/${brandId}/content/${item.id}`}
                  className={`flex flex-wrap items-center gap-2 py-2 hover:bg-muted/40 ${
                    item.is_escalated ? "border-l-2 border-amber-500 pl-2" : ""
                  }`}
                >
                  <span className="min-w-40 flex-1 text-sm font-medium">{item.title}</span>
                  {showCountdown && item.content_type === "trend" && item.expiry_at ? (
                    <CountdownBadge expiryAt={item.expiry_at} />
                  ) : null}
                  <StatusBadge status={item.status} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
