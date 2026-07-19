"use client";

import { AlertTriangle, Clock, Hourglass } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";

const ESCALATION_HOURS = 24; // mirrors api/app/services/priority.py

function formatRemaining(ms: number): string {
  if (ms <= 0) return "Expired";
  const totalMinutes = Math.floor(ms / 60_000);
  const days = Math.floor(totalMinutes / (60 * 24));
  const hours = Math.floor((totalMinutes % (60 * 24)) / 60);
  const minutes = totalMinutes % 60;
  if (days > 0) return `${days}d ${hours}h left`;
  if (hours > 0) return `${hours}h ${minutes}m left`;
  return `${minutes}m left`;
}

/** Live countdown to a trend deadline (FR-TREND-2). Ticks each minute. */
export function CountdownBadge({ expiryAt }: { expiryAt: string }) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(timer);
  }, []);

  const remaining = new Date(expiryAt).getTime() - now;
  const expired = remaining <= 0;
  const escalated = !expired && remaining <= ESCALATION_HOURS * 3_600_000;

  const className = expired
    ? "bg-destructive/10 text-destructive"
    : escalated
      ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200"
      : "bg-muted text-muted-foreground";

  const Icon = expired ? AlertTriangle : escalated ? Hourglass : Clock;

  return (
    <Badge className={className}>
      <Icon aria-hidden className="size-3" />
      {formatRemaining(remaining)}
    </Badge>
  );
}
