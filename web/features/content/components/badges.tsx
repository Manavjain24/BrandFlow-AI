import { Badge } from "@/components/ui/badge";

import type { ContentStatus, ContentType } from "../api";

// Color + label together — never color alone (WCAG, NFR-4).
const STATUS_STYLES: Record<ContentStatus, { label: string; className: string }> = {
  draft: { label: "Draft", className: "bg-muted text-muted-foreground" },
  in_review: {
    label: "In review",
    className: "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300",
  },
  revision_requested: {
    label: "Revision requested",
    className: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  },
  approved: {
    label: "Approved",
    className: "bg-green-100 text-green-800 dark:bg-green-950 dark:text-green-300",
  },
  scheduled: {
    label: "Scheduled",
    className: "bg-violet-100 text-violet-800 dark:bg-violet-950 dark:text-violet-300",
  },
  published: {
    label: "Published",
    className: "bg-green-600 text-white dark:bg-green-700",
  },
  rejected: {
    label: "Rejected",
    className: "bg-destructive/10 text-destructive",
  },
};

export function StatusBadge({ status }: { status: ContentStatus }) {
  const style = STATUS_STYLES[status];
  return <Badge className={style.className}>{style.label}</Badge>;
}

const TYPE_LABELS: Record<ContentType, string> = {
  evergreen: "Evergreen",
  campaign: "Campaign",
  trend: "Trend",
};

export function TypeBadge({ type }: { type: ContentType }) {
  return <Badge variant="outline">{TYPE_LABELS[type]}</Badge>;
}

const PRIORITY_EXPLAINER =
  "Priority = type weight (Trend 50 · Campaign 30 · Evergreen 10) + urgency, " +
  "which ramps to +50 over the last 72 hours before a deadline.";

export function PriorityBadge({ score }: { score: number }) {
  return (
    <Badge variant="outline" title={PRIORITY_EXPLAINER}>
      <span className="tabular-nums">P{score}</span>
    </Badge>
  );
}
