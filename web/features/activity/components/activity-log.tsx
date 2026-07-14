"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

import type { ActivityLogRow } from "../api";
import { useActivity } from "../hooks";

const ACTION_FILTERS: { value: string; label: string }[] = [
  { value: "", label: "All activity" },
  { value: "content.transitioned", label: "Transitions" },
  { value: "content.created", label: "Created" },
  { value: "comment.added", label: "Comments" },
  { value: "member.added", label: "Members" },
  { value: "ai_review.completed", label: "AI reviews" },
];

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function describe(row: ActivityLogRow): string {
  const meta = row.metadata;
  switch (row.action) {
    case "content.transitioned":
      return `moved content ${meta.from ?? "?"} → ${meta.to ?? "?"}`;
    case "content.created":
      return `created content "${meta.title ?? ""}"`;
    case "content.updated":
      return "edited content";
    case "content.deleted":
      return `deleted content "${meta.title ?? ""}"`;
    case "comment.added":
      return "added a comment";
    case "member.added":
      return `added a member (${meta.role ?? ""})`;
    case "member.role_changed":
      return `changed a role ${meta.from ?? "?"} → ${meta.to ?? "?"}`;
    case "member.removed":
      return "removed a member";
    case "ai_review.completed":
      return "AI review completed";
    default:
      return row.action.replace(/[._]/g, " ");
  }
}

export function ActivityLog({ brandId }: { brandId: string }) {
  const [action, setAction] = useState("");
  const { data, isPending, isError, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } =
    useActivity(brandId, action || undefined);

  const rows = data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="activity-filter">
          Filter by action
        </label>
        <select
          id="activity-filter"
          className="h-8 rounded-md border border-input bg-background px-2 text-sm"
          value={action}
          onChange={(event) => setAction(event.target.value)}
        >
          {ACTION_FILTERS.map((filter) => (
            <option key={filter.value} value={filter.value}>
              {filter.label}
            </option>
          ))}
        </select>
      </div>

      {isPending ? (
        <div className="flex flex-col gap-2" aria-busy="true">
          {Array.from({ length: 5 }).map((_, index) => (
            <Skeleton key={index} className="h-10 w-full" />
          ))}
        </div>
      ) : isError ? (
        <p role="alert" className="text-sm text-destructive">
          Could not load the activity log.{" "}
          <button className="underline" onClick={() => refetch()}>
            Retry
          </button>
        </p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">No activity recorded yet.</p>
      ) : (
        <>
          <ul className="flex flex-col divide-y">
            {rows.map((row) => (
              <li key={row.id} className="flex flex-wrap items-center gap-2 py-2.5 text-sm">
                <Badge variant="outline" className="font-normal">
                  {row.actor_name}
                </Badge>
                <span className="flex-1">{describe(row)}</span>
                <span className="text-xs text-muted-foreground">{formatTime(row.created_at)}</span>
              </li>
            ))}
          </ul>
          {hasNextPage ? (
            <Button
              variant="outline"
              size="sm"
              className="self-center"
              disabled={isFetchingNextPage}
              onClick={() => fetchNextPage()}
            >
              {isFetchingNextPage ? "Loading…" : "Load more"}
            </Button>
          ) : null}
        </>
      )}
    </div>
  );
}
