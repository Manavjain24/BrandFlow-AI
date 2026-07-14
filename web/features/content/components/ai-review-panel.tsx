"use client";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import type { AIReviewScores, ContentStatus } from "../api";
import { useAIReview, useRetryAIReview } from "../hooks";

const SCORE_LABELS: { key: keyof AIReviewScores; label: string }[] = [
  { key: "brand_consistency", label: "Brand consistency" },
  { key: "originality", label: "Originality" },
  { key: "tone_match", label: "Tone match" },
  { key: "readability", label: "Readability" },
  { key: "cta_quality", label: "CTA quality" },
  { key: "audience_match", label: "Audience match" },
];

function scoreColor(value: number): string {
  if (value >= 75) return "bg-green-500";
  if (value >= 50) return "bg-amber-500";
  return "bg-destructive";
}

function ScoreBar({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-32 shrink-0 text-xs text-muted-foreground">{label}</span>
      {value === null ? (
        <span className="text-xs text-muted-foreground">—</span>
      ) : (
        <>
          <span
            className="h-2 flex-1 overflow-hidden rounded-full bg-muted"
            role="meter"
            aria-valuenow={value}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={label}
          >
            <span
              className={`block h-full ${scoreColor(value)}`}
              style={{ width: `${value}%` }}
            />
          </span>
          <span className="w-8 text-right text-xs tabular-nums">{value}</span>
        </>
      )}
    </div>
  );
}

const SEVERITY_STYLES: Record<string, string> = {
  high: "border-destructive/50 bg-destructive/5 text-destructive",
  medium: "border-amber-500/50 bg-amber-50 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
};

/**
 * Advisory AI brand review (FR-AI-1..3). Concrete findings are shown *before*
 * and as prominently as the scores — they carry value even when the LLM is
 * unavailable. Nothing here gates approval.
 */
export function AIReviewPanel({
  contentId,
  status,
}: {
  contentId: string;
  status: ContentStatus;
}) {
  // A review exists only once submitted for review at least once.
  const everSubmitted = status !== "draft";
  const review = useAIReview(contentId, everSubmitted);
  const retry = useRetryAIReview(contentId);

  if (!everSubmitted) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">AI brand review</CardTitle>
          <CardDescription>Runs automatically when you submit for review.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">AI brand review</CardTitle>
        <CardDescription>Advisory only — it never blocks approval.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {review.isPending ? (
          <div className="flex flex-col gap-2" aria-busy="true">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-3/4" />
          </div>
        ) : review.isError ? (
          <p className="text-xs text-muted-foreground">
            No review yet for the current version.
          </p>
        ) : (
          <>
            {review.data.status === "failed" ? (
              <p
                role="status"
                className="rounded-md border border-amber-500/40 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-200"
              >
                {review.data.error} The rule-based checks below still apply.
              </p>
            ) : null}

            {/* Concrete findings first — FR-AI-2 prominence. */}
            {review.data.findings.length > 0 ? (
              <div className="flex flex-col gap-1.5">
                <h3 className="text-xs font-medium">Flags</h3>
                {review.data.findings.map((finding, index) => (
                  <p
                    key={index}
                    className={`rounded-md border px-2.5 py-1.5 text-xs ${
                      SEVERITY_STYLES[finding.severity] ?? "border-border"
                    }`}
                  >
                    {finding.message}
                  </p>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">
                No rule violations found (forbidden words, CTA).
              </p>
            )}

            <div className="flex flex-col gap-1.5">
              <h3 className="text-xs font-medium">Scores</h3>
              {SCORE_LABELS.map(({ key, label }) => (
                <ScoreBar key={key} label={label} value={review.data.scores[key]} />
              ))}
            </div>

            {review.data.suggestions.length > 0 ? (
              <div className="flex flex-col gap-1">
                <h3 className="text-xs font-medium">Suggestions</h3>
                <ul className="list-disc pl-4 text-xs text-muted-foreground">
                  {review.data.suggestions.map((suggestion, index) => (
                    <li key={index}>{suggestion}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div className="flex items-center justify-between">
              <span className="text-xs text-muted-foreground">
                {review.data.model ? `via ${review.data.model}` : ""}
              </span>
              <Button
                variant="outline"
                size="xs"
                disabled={retry.isPending}
                onClick={() => retry.mutate()}
              >
                {retry.isPending ? "Re-running…" : "Re-run"}
              </Button>
            </div>
            {retry.error ? (
              <p role="alert" className="text-xs text-destructive">
                {retry.error.message}
              </p>
            ) : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
