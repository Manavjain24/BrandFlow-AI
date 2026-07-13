"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

import type { ContentDetail, ContentStatus } from "../api";
import { useTransition } from "../hooks";
import { StatusBadge } from "./badges";

const ACTION_LABELS: Partial<Record<ContentStatus, string>> = {
  in_review: "Submit for review",
  approved: "Approve",
  revision_requested: "Request revision",
  rejected: "Reject",
  scheduled: "Schedule",
  published: "Publish",
};

const NEEDS_NOTE: ContentStatus[] = ["revision_requested", "rejected"];

export function WorkflowCard({ brandId, content }: { brandId: string; content: ContentDetail }) {
  const transition = useTransition(brandId, content.id);
  // A pending action that needs extra input (note or schedule date).
  const [pendingAction, setPendingAction] = useState<ContentStatus | null>(null);
  const [note, setNote] = useState("");
  const [scheduleLocal, setScheduleLocal] = useState("");

  const run = (to_status: ContentStatus, extra?: { note?: string; scheduled_for?: string }) => {
    transition.mutate(
      { to_status, ...extra },
      {
        onSuccess: () => {
          setPendingAction(null);
          setNote("");
          setScheduleLocal("");
        },
      },
    );
  };

  const onAction = (target: ContentStatus) => {
    if (NEEDS_NOTE.includes(target) || target === "scheduled") {
      setPendingAction(target);
      transition.reset();
    } else {
      run(target);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Workflow</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex items-center gap-2">
          <StatusBadge status={content.status} />
          {content.scheduled_for && content.status === "scheduled" ? (
            <span className="text-xs text-muted-foreground">
              for {new Date(content.scheduled_for).toLocaleString()}
            </span>
          ) : null}
        </div>

        {content.available_transitions.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {content.available_transitions.map((target) => (
              <Button
                key={target}
                size="sm"
                variant={target === "rejected" ? "destructive" : "default"}
                disabled={transition.isPending}
                onClick={() => onAction(target)}
              >
                {ACTION_LABELS[target] ?? target}
              </Button>
            ))}
          </div>
        ) : (
          <p className="text-xs text-muted-foreground">
            No actions available for you at this stage.
          </p>
        )}

        {pendingAction && NEEDS_NOTE.includes(pendingAction) ? (
          <div className="flex flex-col gap-2 rounded-md border p-3">
            <Label htmlFor="transition-note">
              {pendingAction === "rejected" ? "Why is this rejected?" : "What needs to change?"}
            </Label>
            <Textarea
              id="transition-note"
              rows={3}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
            <div className="flex gap-2">
              <Button
                size="sm"
                disabled={transition.isPending || note.trim() === ""}
                onClick={() => run(pendingAction, { note })}
              >
                {transition.isPending ? "Sending…" : ACTION_LABELS[pendingAction]}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setPendingAction(null)}>
                Cancel
              </Button>
            </div>
          </div>
        ) : null}

        {pendingAction === "scheduled" ? (
          <div className="flex flex-col gap-2 rounded-md border p-3">
            <Label htmlFor="schedule-datetime">Publish at</Label>
            <Input
              id="schedule-datetime"
              type="datetime-local"
              value={scheduleLocal}
              onChange={(event) => setScheduleLocal(event.target.value)}
            />
            <div className="flex gap-2">
              <Button
                size="sm"
                disabled={transition.isPending || scheduleLocal === ""}
                onClick={() =>
                  run("scheduled", { scheduled_for: new Date(scheduleLocal).toISOString() })
                }
              >
                {transition.isPending ? "Scheduling…" : "Schedule"}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setPendingAction(null)}>
                Cancel
              </Button>
            </div>
          </div>
        ) : null}

        {transition.error ? (
          <p role="alert" className="text-xs text-destructive">
            {transition.error.message}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
