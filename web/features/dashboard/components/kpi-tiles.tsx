"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

import type { Dashboard } from "../api";

function Tile({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <Card>
      <CardHeader className="pb-1">
        <CardTitle className="text-xs font-medium text-muted-foreground">{label}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-2xl font-semibold tabular-nums">{value}</p>
        {hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
      </CardContent>
    </Card>
  );
}

function formatHours(hours: number | null): string {
  if (hours === null) return "—";
  if (hours < 1) return `${Math.round(hours * 60)}m`;
  if (hours < 48) return `${hours.toFixed(1)}h`;
  return `${Math.round(hours / 24)}d`;
}

export function KpiTiles({ dashboard }: { dashboard: Dashboard }) {
  const scored = dashboard.reviewed_count > 0;
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <Tile
        label="Pending approvals"
        value={String(dashboard.pending_count)}
        hint="awaiting a decision"
      />
      <Tile
        label="Avg approval time"
        value={formatHours(dashboard.avg_approval_time_hours)}
        hint="last 30 days"
      />
      <Tile
        label="Brand score"
        value={scored ? String(dashboard.brand_score) : "—"}
        hint={scored ? `avg of ${dashboard.reviewed_count} reviews` : "no reviews yet"}
      />
      <Tile
        label="Originality score"
        value={scored ? String(dashboard.originality_score) : "—"}
        hint={scored ? "last 30 days" : "no reviews yet"}
      />
    </div>
  );
}
