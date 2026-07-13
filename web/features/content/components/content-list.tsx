"use client";

import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

import type { ContentListFilters, ContentStatus, ContentType } from "../api";
import { useContentList } from "../hooks";
import { PriorityBadge, StatusBadge, TypeBadge } from "./badges";
import { CountdownBadge } from "./countdown-badge";

const STATUSES: ContentStatus[] = [
  "draft",
  "in_review",
  "revision_requested",
  "approved",
  "scheduled",
  "published",
  "rejected",
];
const TYPES: ContentType[] = ["evergreen", "campaign", "trend"];

const selectClass =
  "h-8 rounded-md border border-input bg-background px-2 text-sm focus-visible:outline-2";

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function ContentList({ brandId }: { brandId: string }) {
  const [filters, setFilters] = useState<ContentListFilters>({ sort: "priority", offset: 0 });
  const { data, isPending, isError, refetch } = useContentList(brandId, filters);

  const patchFilters = (patch: Partial<ContentListFilters>) =>
    setFilters((current) => ({ ...current, ...patch, offset: 0 }));

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3" role="group" aria-label="Filters">
        <label className="flex items-center gap-1.5 text-sm">
          Status
          <select
            className={selectClass}
            value={filters.status ?? ""}
            onChange={(e) =>
              patchFilters({ status: (e.target.value || undefined) as ContentStatus | undefined })
            }
          >
            <option value="">All</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {status.replace("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-sm">
          Type
          <select
            className={selectClass}
            value={filters.type ?? ""}
            onChange={(e) =>
              patchFilters({ type: (e.target.value || undefined) as ContentType | undefined })
            }
          >
            <option value="">All</option>
            {TYPES.map((type) => (
              <option key={type} value={type}>
                {type}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-sm">
          Sort
          <select
            className={selectClass}
            value={filters.sort}
            onChange={(e) =>
              patchFilters({ sort: e.target.value as ContentListFilters["sort"] })
            }
          >
            <option value="priority">Priority</option>
            <option value="updated">Last updated</option>
            <option value="created">Newest</option>
            <option value="expiry">Expiry</option>
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={filters.assignedToMe ?? false}
            onChange={(e) => patchFilters({ assignedToMe: e.target.checked || undefined })}
          />
          Assigned to me
        </label>
        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={filters.includeExpired ?? false}
            onChange={(e) => patchFilters({ includeExpired: e.target.checked || undefined })}
          />
          Show expired
        </label>
      </div>

      {isPending ? (
        <div className="flex flex-col gap-2" aria-busy="true">
          {[1, 2, 3].map((n) => (
            <Skeleton key={n} className="h-14 w-full" />
          ))}
        </div>
      ) : isError ? (
        <p role="alert" className="text-sm text-destructive">
          Could not load content.{" "}
          <button className="underline" onClick={() => refetch()}>
            Retry
          </button>
        </p>
      ) : data.items.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-10 text-center">
          <p className="text-sm text-muted-foreground">
            {data.total === 0 && !filters.status && !filters.type && !filters.assignedToMe
              ? "No content yet — create the first piece."
              : "Nothing matches these filters."}
          </p>
          <Button nativeButton={false} render={<Link href={`/b/${brandId}/content/new`} />}>
            Create content
          </Button>
        </div>
      ) : (
        <>
          <ul className="divide-y rounded-lg border">
            {data.items.map((item) => (
              <li key={item.id}>
                <Link
                  href={`/b/${brandId}/content/${item.id}`}
                  className={`flex flex-wrap items-center gap-3 px-4 py-3 hover:bg-muted/50 ${
                    item.is_escalated ? "border-l-2 border-amber-500" : ""
                  }`}
                >
                  <div className="min-w-48 flex-1">
                    <p className="text-sm font-medium">{item.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {item.author_name}
                      {item.assignees.length > 0 &&
                        ` · assigned: ${item.assignees.map((a) => a.name).join(", ")}`}
                    </p>
                  </div>
                  {item.content_type === "trend" && item.expiry_at ? (
                    <CountdownBadge expiryAt={item.expiry_at} />
                  ) : null}
                  <PriorityBadge score={item.priority_score} />
                  <TypeBadge type={item.content_type} />
                  <StatusBadge status={item.status} />
                  <span className="w-28 text-right text-xs text-muted-foreground">
                    updated {formatDate(item.updated_at)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <span>
              {data.total} item{data.total === 1 ? "" : "s"}
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={(filters.offset ?? 0) === 0}
                onClick={() =>
                  setFilters((c) => ({ ...c, offset: Math.max(0, (c.offset ?? 0) - data.limit) }))
                }
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={(filters.offset ?? 0) + data.limit >= data.total}
                onClick={() => setFilters((c) => ({ ...c, offset: (c.offset ?? 0) + data.limit }))}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
