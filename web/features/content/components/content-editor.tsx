"use client";

import { Hourglass } from "lucide-react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useMembers } from "@/features/brand/hooks";

import type { ContentDetail } from "../api";
import {
  useDeleteAttachment,
  useDeleteContent,
  useSetAssignees,
  useUpdateContent,
  useUploadAttachment,
} from "../hooks";
import { contentFormSchema, expiryToIso, isoToLocal, type ContentFormInput } from "../schemas";
import { AIReviewPanel } from "./ai-review-panel";
import { TypeBadge } from "./badges";
import { CommentsPanel } from "./comments-panel";
import { CountdownBadge } from "./countdown-badge";
import { HistoryPanel } from "./history-panel";
import { VersionsPanel } from "./versions-panel";
import { WorkflowCard } from "./workflow-card";

const selectClass =
  "h-9 rounded-md border border-input bg-background px-2 text-sm focus-visible:outline-2";

function toFormValues(content: ContentDetail): ContentFormInput {
  return {
    title: content.title,
    body: content.body,
    content_type: content.content_type,
    channel: content.channel,
    expiry_local: isoToLocal(content.expiry_at),
  };
}

export function ContentEditor({ brandId, content }: { brandId: string; content: ContentDetail }) {
  const update = useUpdateContent(brandId, content.id);
  const deleteContent = useDeleteContent(brandId);
  const setAssignees = useSetAssignees(brandId, content.id);
  const upload = useUploadAttachment(brandId, content.id);
  const deleteAttachment = useDeleteAttachment(brandId, content.id);
  const members = useMembers(brandId);
  const fileRef = useRef<HTMLInputElement>(null);
  const [savedAt, setSavedAt] = useState<Date | null>(null);

  const readOnly = !content.can_edit;
  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors, isDirty },
  } = useForm<ContentFormInput>({
    resolver: zodResolver(contentFormSchema),
    defaultValues: toFormValues(content),
  });

  const contentType = watch("content_type");

  // FR-CONT-4: warn before leaving with unsaved changes.
  useEffect(() => {
    if (!isDirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [isDirty]);

  const save = handleSubmit((values) => {
    update.mutate(
      {
        title: values.title,
        body: values.body,
        content_type: values.content_type,
        channel: values.channel,
        expiry_at: expiryToIso(values.expiry_local),
      },
      {
        onSuccess: (fresh) => {
          reset(toFormValues(fresh));
          setSavedAt(new Date());
        },
      },
    );
  });

  // FR-CONT-4: autosave when focus leaves a dirty form.
  const onFormBlur = () => {
    if (isDirty && !update.isPending && !readOnly) void save();
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div className="flex flex-col gap-6">
      <form noValidate className="flex flex-col gap-4" onBlur={onFormBlur} onSubmit={save}>
        <fieldset disabled={readOnly || update.isPending} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="content-title">Title</Label>
            <Input id="content-title" {...register("title")} aria-invalid={!!errors.title} />
            {errors.title ? (
              <p role="alert" className="text-sm text-destructive">
                {errors.title.message}
              </p>
            ) : null}
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="content-body">Body</Label>
            <Textarea id="content-body" rows={14} {...register("body")} />
          </div>
        </fieldset>

        {update.error ? (
          <p role="alert" className="text-sm text-destructive">
            {update.error.message}
          </p>
        ) : null}

        {!readOnly ? (
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={update.isPending || !isDirty}>
              {update.isPending ? "Saving…" : "Save"}
            </Button>
            <span role="status" className="text-xs text-muted-foreground">
              {update.isPending
                ? ""
                : isDirty
                  ? "Unsaved changes"
                  : savedAt
                    ? `Saved ${savedAt.toLocaleTimeString()}`
                    : ""}
            </span>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            This content is {content.status.replace("_", " ")} — editing is locked.
          </p>
        )}

        <fieldset
          disabled={readOnly || update.isPending}
          className="grid gap-4 rounded-lg border p-4 sm:grid-cols-3"
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="content-type">Type</Label>
            <select id="content-type" className={selectClass} {...register("content_type")}>
              <option value="evergreen">Evergreen</option>
              <option value="campaign">Campaign</option>
              <option value="trend">Trend</option>
            </select>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="content-channel">Channel</Label>
            <Input id="content-channel" placeholder="Instagram" {...register("channel")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="content-expiry">
              Expiry {contentType === "trend" ? "" : "(optional)"}
            </Label>
            <Input
              id="content-expiry"
              type="datetime-local"
              {...register("expiry_local")}
              aria-invalid={!!errors.expiry_local}
            />
            {errors.expiry_local ? (
              <p role="alert" className="text-sm text-destructive">
                {errors.expiry_local.message}
              </p>
            ) : null}
          </div>
        </fieldset>
      </form>

      <CommentsPanel contentId={content.id} />
      </div>

      <aside className="flex flex-col gap-4">
        <WorkflowCard brandId={brandId} content={content} />
        <div className="flex flex-wrap items-center gap-2 px-1 text-xs text-muted-foreground">
          <TypeBadge type={content.content_type} />
          {content.content_type === "trend" && content.expiry_at ? (
            <CountdownBadge expiryAt={content.expiry_at} />
          ) : null}
          <span>· by {content.author_name}</span>
        </div>
        {content.is_escalated ? (
          <p
            role="status"
            className="flex items-start gap-1.5 rounded-md bg-amber-100 px-3 py-2 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-200"
          >
            <Hourglass aria-hidden className="mt-0.5 size-3.5 shrink-0" />
            This trend piece is within 24 hours of expiry and still unresolved — prioritize it.
          </p>
        ) : null}

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Assignees</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {members.isPending ? (
              <p className="text-xs text-muted-foreground">Loading members…</p>
            ) : members.isError ? (
              <p role="alert" className="text-xs text-destructive">
                Could not load members.
              </p>
            ) : (
              members.data.map((member) => {
                const checked = content.assignees.some((a) => a.user_id === member.user_id);
                return (
                  <label key={member.user_id} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={setAssignees.isPending}
                      onChange={(event) => {
                        const ids = new Set(content.assignees.map((a) => a.user_id));
                        if (event.target.checked) ids.add(member.user_id);
                        else ids.delete(member.user_id);
                        setAssignees.mutate([...ids]);
                      }}
                    />
                    {member.name}
                    <span className="text-xs text-muted-foreground">{member.role}</span>
                  </label>
                );
              })
            )}
            {setAssignees.error ? (
              <p role="alert" className="text-xs text-destructive">
                {setAssignees.error.message}
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Media</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {content.attachments.length === 0 ? (
              <p className="text-xs text-muted-foreground">No media attached.</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {content.attachments.map((attachment) => (
                  <li key={attachment.id} className="flex items-center gap-2">
                    {/* Signed, short-lived URL from the API (SEC-8). */}
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={attachment.url}
                      alt={attachment.file_name}
                      className="h-12 w-12 rounded object-cover"
                    />
                    <span className="flex-1 truncate text-xs">{attachment.file_name}</span>
                    {!readOnly ? (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={deleteAttachment.isPending}
                        onClick={() => deleteAttachment.mutate(attachment.id)}
                      >
                        Remove
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
            {!readOnly ? (
              <>
                <input
                  ref={fileRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp,image/gif"
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) upload.mutate(file);
                    event.target.value = "";
                  }}
                />
                <Button
                  variant="outline"
                  size="sm"
                  disabled={upload.isPending}
                  onClick={() => fileRef.current?.click()}
                >
                  {upload.isPending ? "Uploading…" : "Attach image"}
                </Button>
                {upload.error ? (
                  <p role="alert" className="text-xs text-destructive">
                    {upload.error.message}
                  </p>
                ) : null}
              </>
            ) : null}
          </CardContent>
        </Card>

        <AIReviewPanel contentId={content.id} status={content.status} />
        <HistoryPanel contentId={content.id} />
        <VersionsPanel contentId={content.id} />

        {content.can_delete ? (
          <Button
            variant="destructive"
            disabled={deleteContent.isPending}
            onClick={() => {
              if (window.confirm(`Delete "${content.title}"? This cannot be undone here.`)) {
                deleteContent.mutate(content.id);
              }
            }}
          >
            {deleteContent.isPending ? "Deleting…" : "Delete content"}
          </Button>
        ) : null}
      </aside>
    </div>
  );
}
