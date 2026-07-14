"use client";

import { useState } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import type { Analytics, AnalyticsPeriod } from "../api";
import { useAnalytics } from "../hooks";

const PERIODS: AnalyticsPeriod[] = [7, 30, 90];

// Below this many completed approvals, we show an honest note instead of
// numbers that would over-read from tiny samples (AC §8).
const MIN_SAMPLE = 3;

function formatHours(hours: number | null): string {
  if (hours === null) return "—";
  if (hours < 1) return `${Math.round(hours * 60)}m`;
  if (hours < 48) return `${hours.toFixed(1)}h`;
  return `${Math.round(hours / 24)}d`;
}

function StatCard({
  title,
  value,
  hint,
  insufficient,
}: {
  title: string;
  value: string;
  hint?: string;
  insufficient?: boolean;
}) {
  return (
    <Card>
      <CardHeader className="pb-1">
        <CardTitle className="text-xs font-medium text-muted-foreground">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {insufficient ? (
          <p className="text-sm text-muted-foreground">Not enough data yet</p>
        ) : (
          <>
            <p className="text-2xl font-semibold tabular-nums">{value}</p>
            {hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}

function Bars({ data }: { data: Analytics }) {
  const max = Math.max(1, ...data.revision_distribution.map((b) => b.items));
  return (
    <div className="flex flex-col gap-2">
      {data.revision_distribution.map((bucket) => (
        <div key={bucket.label} className="flex items-center gap-3 text-sm">
          <span className="w-8 text-right text-muted-foreground">{bucket.label}</span>
          <div className="h-4 flex-1 overflow-hidden rounded bg-muted">
            <div
              className="h-full bg-primary/70"
              style={{ width: `${(bucket.items / max) * 100}%` }}
            />
          </div>
          <span className="w-8 tabular-nums text-muted-foreground">{bucket.items}</span>
        </div>
      ))}
    </div>
  );
}

export function AnalyticsView({ brandId }: { brandId: string }) {
  const [period, setPeriod] = useState<AnalyticsPeriod>(30);
  const { data, isPending, isError, refetch } = useAnalytics(brandId, period);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted-foreground">Period:</span>
        {PERIODS.map((option) => (
          <button
            key={option}
            type="button"
            aria-pressed={period === option}
            onClick={() => setPeriod(option)}
            className={`rounded-md border px-3 py-1 text-sm ${
              period === option
                ? "border-primary bg-primary/10 font-medium"
                : "border-input text-muted-foreground hover:text-foreground"
            }`}
          >
            {option}d
          </button>
        ))}
      </div>

      {isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-24 w-full" />
          ))}
        </div>
      ) : isError ? (
        <p role="alert" className="text-sm text-destructive">
          Could not load analytics.{" "}
          <button className="underline" onClick={() => refetch()}>
            Retry
          </button>
        </p>
      ) : (
        <AnalyticsBody data={data} />
      )}
    </div>
  );
}

function AnalyticsBody({ data }: { data: Analytics }) {
  const thin = data.approvals_count < MIN_SAMPLE;
  return (
    <div className="flex flex-col gap-6">
      {thin ? (
        <p className="rounded-md bg-muted/60 px-3 py-2 text-sm text-muted-foreground">
          Only {data.approvals_count} completed approval
          {data.approvals_count === 1 ? "" : "s"} in this period — metrics will sharpen as more
          content moves through the workflow.
        </p>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Avg approval time"
          value={formatHours(data.avg_approval_time_hours)}
          hint={`${data.approvals_count} approved`}
          insufficient={thin}
        />
        <StatCard
          title="Publishing speed"
          value={formatHours(data.publishing_speed_hours)}
          hint={`${data.published_count} published · create → publish`}
          insufficient={data.published_count === 0}
        />
        <StatCard
          title="Avg revisions / item"
          value={data.revision_avg === null ? "—" : data.revision_avg.toFixed(2)}
          hint={`${data.revision_sample} items submitted`}
          insufficient={data.revision_sample === 0}
        />
        <StatCard
          title="Trend on-time publish"
          value={
            data.trend_on_time_rate === null
              ? "—"
              : `${Math.round(data.trend_on_time_rate * 100)}%`
          }
          hint={`${data.trend_on_time}/${data.trend_published} published before expiry`}
          insufficient={data.trend_published === 0}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Approval bottlenecks</CardTitle>
            <CardDescription>Mean time content sits in review, per approver.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.bottlenecks.length === 0 ? (
              <p className="text-sm text-muted-foreground">No decisions in this period.</p>
            ) : (
              <ul className="flex flex-col divide-y">
                {data.bottlenecks.map((row) => (
                  <li key={row.approver_name} className="flex items-center gap-3 py-2 text-sm">
                    <span className="flex-1 font-medium">{row.approver_name}</span>
                    <span className="text-muted-foreground">{row.decisions} decisions</span>
                    <span className="w-16 text-right tabular-nums">
                      {formatHours(row.avg_time_in_review_hours)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Longest waiting now</CardTitle>
            <CardDescription>Content currently stuck in review.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.longest_waiting.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nothing is waiting for review.</p>
            ) : (
              <ul className="flex flex-col divide-y">
                {data.longest_waiting.map((item) => (
                  <li key={item.content_id} className="flex items-center gap-3 py-2 text-sm">
                    <span className="flex-1 truncate">{item.title}</span>
                    <span className="w-16 text-right tabular-nums text-muted-foreground">
                      {formatHours(item.waiting_hours)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Revision distribution</CardTitle>
            <CardDescription>How many revision rounds items needed.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.revision_sample === 0 ? (
              <p className="text-sm text-muted-foreground">No items submitted in this period.</p>
            ) : (
              <Bars data={data} />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
