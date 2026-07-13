"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";

import { useAddComment, useComments } from "../hooks";

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** The single home for feedback (FR-APPR-6) — the P4 fix. */
export function CommentsPanel({ contentId }: { contentId: string }) {
  const comments = useComments(contentId);
  const addComment = useAddComment(contentId);
  const [draft, setDraft] = useState("");

  const submit = () => {
    const body = draft.trim();
    if (!body) return;
    addComment.mutate(body);
    setDraft("");
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Comments</CardTitle>
        <CardDescription>All feedback lives here — not in chat threads.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {comments.isPending ? (
          <div className="flex flex-col gap-2" aria-busy="true">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-3/4" />
          </div>
        ) : comments.isError ? (
          <p role="alert" className="text-sm text-destructive">
            Could not load comments.{" "}
            <button className="underline" onClick={() => comments.refetch()}>
              Retry
            </button>
          </p>
        ) : comments.data.length === 0 ? (
          <p className="text-sm text-muted-foreground">No comments yet.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {comments.data.map((comment) => (
              <li key={comment.id} className="rounded-md bg-muted/50 p-3">
                <p className="text-xs text-muted-foreground">
                  <span className="font-medium text-foreground">{comment.author_name}</span>{" "}
                  · {formatTime(comment.created_at)}
                  {comment.id.startsWith("optimistic-") ? " · sending…" : ""}
                </p>
                <p className="mt-1 text-sm whitespace-pre-wrap">{comment.body}</p>
              </li>
            ))}
          </ul>
        )}

        {addComment.error ? (
          <p role="alert" className="text-sm text-destructive">
            {addComment.error.message}
          </p>
        ) : null}

        <form
          className="flex flex-col gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <label className="sr-only" htmlFor="comment-draft">
            Add a comment
          </label>
          <Textarea
            id="comment-draft"
            rows={2}
            placeholder="Write a comment…"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
          />
          <Button type="submit" size="sm" className="self-end" disabled={draft.trim() === ""}>
            Comment
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
