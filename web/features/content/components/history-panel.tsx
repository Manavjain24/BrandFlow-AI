"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import { useEvents } from "../hooks";
import { StatusBadge } from "./badges";

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Approval history timeline (FR-APPR-5). */
export function HistoryPanel({ contentId }: { contentId: string }) {
  const events = useEvents(contentId);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Approval history</CardTitle>
      </CardHeader>
      <CardContent>
        {events.isPending ? (
          <Skeleton className="h-16 w-full" aria-hidden />
        ) : events.isError ? (
          <p role="alert" className="text-xs text-destructive">
            Could not load history.
          </p>
        ) : events.data.length === 0 ? (
          <p className="text-xs text-muted-foreground">No workflow activity yet.</p>
        ) : (
          <ol className="flex flex-col gap-3">
            {[...events.data].reverse().map((event) => (
              <li key={event.id} className="border-l-2 pl-3">
                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="font-medium">{event.actor_name}</span>
                  <span className="text-muted-foreground">moved to</span>
                  <StatusBadge status={event.to_status} />
                </div>
                {event.note ? (
                  <p className="mt-1 text-xs text-muted-foreground">&ldquo;{event.note}&rdquo;</p>
                ) : null}
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {formatTime(event.created_at)}
                </p>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
