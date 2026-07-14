"use client";

import { Skeleton } from "@/components/ui/skeleton";

import { useDashboard } from "../hooks";
import { DashboardListCard } from "./dashboard-list-card";
import { KpiTiles } from "./kpi-tiles";

/**
 * Role-aware dashboard (FR-DASH-3): managers/admins lead with the approval
 * queue and escalations; creators lead with their assigned work.
 */
export function BrandDashboard({ brandId }: { brandId: string }) {
  const { data, isPending, isError, refetch } = useDashboard(brandId);

  if (isPending) {
    return (
      <div className="flex flex-col gap-4" aria-busy="true">
        <Skeleton className="h-24 w-full" />
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      </div>
    );
  }

  if (isError) {
    return (
      <p role="alert" className="text-sm text-destructive">
        Could not load the dashboard.{" "}
        <button className="underline" onClick={() => refetch()}>
          Retry
        </button>
      </p>
    );
  }

  const isManager = data.my_role === "admin" || data.my_role === "manager";

  const queue = (
    <DashboardListCard
      brandId={brandId}
      title="Pending approvals"
      description="Priority-sorted — act on the top of the queue first."
      items={data.pending_approvals}
      emptyText="Nothing waiting for review."
    />
  );
  const escalations = (
    <DashboardListCard
      brandId={brandId}
      title="Trend deadlines"
      description="Unresolved trend content within 24h of expiry."
      items={data.escalations}
      emptyText="No trend content is escalating."
      showCountdown
      highlight
    />
  );
  const myWork = (
    <DashboardListCard
      brandId={brandId}
      title="My work"
      description="Content assigned to you that still needs attention."
      items={data.my_work}
      emptyText="Nothing assigned to you right now."
    />
  );
  const revisions = (
    <DashboardListCard
      brandId={brandId}
      title="Revision requests"
      items={data.revision_requests}
      emptyText="No open revision requests."
    />
  );
  const trends = (
    <DashboardListCard
      brandId={brandId}
      title="Active trend content"
      items={data.active_trends}
      emptyText="No live trend content."
      showCountdown
    />
  );
  const published = (
    <DashboardListCard
      brandId={brandId}
      title="Recently published"
      items={data.recent_published}
      emptyText="Nothing published yet."
    />
  );

  return (
    <div className="flex flex-col gap-6">
      <KpiTiles dashboard={data} />
      <div className="grid gap-4 lg:grid-cols-2">
        {isManager ? (
          <>
            {queue}
            {escalations}
            {revisions}
            {trends}
            {published}
            {myWork}
          </>
        ) : (
          <>
            {myWork}
            {revisions}
            {escalations}
            {trends}
            {published}
          </>
        )}
      </div>
    </div>
  );
}
