"use client";

import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";

import { useApiHealth } from "../hooks";

/**
 * Live backend connectivity indicator (M1 skeleton proof).
 * Demonstrates the loading / error / success state contract (NFR-5).
 */
export function ApiStatus() {
  const { data, isPending, isError, refetch } = useApiHealth();

  if (isPending) {
    return <Skeleton className="h-6 w-32" aria-hidden />;
  }

  if (isError) {
    return (
      <span role="status" className="inline-flex items-center gap-2">
        <Badge variant="destructive">API unreachable</Badge>
        <button
          type="button"
          onClick={() => refetch()}
          className="text-sm underline underline-offset-4"
        >
          Retry
        </button>
      </span>
    );
  }

  return (
    <span role="status" className="inline-flex items-center gap-2">
      <Badge>API {data.status}</Badge>
      <span className="text-sm text-muted-foreground">
        {data.service} v{data.version}
      </span>
    </span>
  );
}
