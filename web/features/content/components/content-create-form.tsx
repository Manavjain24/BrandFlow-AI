"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { useCreateContent } from "../hooks";
import { contentFormSchema, expiryToIso, type ContentFormInput } from "../schemas";

const selectClass =
  "h-9 rounded-md border border-input bg-background px-2 text-sm focus-visible:outline-2";

export function ContentCreateForm({ brandId }: { brandId: string }) {
  const create = useCreateContent(brandId);
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<ContentFormInput>({
    resolver: zodResolver(contentFormSchema),
    defaultValues: {
      title: "",
      body: "",
      content_type: "evergreen",
      channel: null,
      expiry_local: "",
    },
  });

  const contentType = watch("content_type");

  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={handleSubmit((values) =>
        create.mutate({
          title: values.title,
          body: values.body,
          content_type: values.content_type,
          channel: values.channel,
          expiry_at: expiryToIso(values.expiry_local),
        }),
      )}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="new-title">Title</Label>
        <Input id="new-title" {...register("title")} aria-invalid={!!errors.title} />
        {errors.title ? (
          <p role="alert" className="text-sm text-destructive">
            {errors.title.message}
          </p>
        ) : null}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="new-type">Type</Label>
          <select id="new-type" className={selectClass} {...register("content_type")}>
            <option value="evergreen">Evergreen</option>
            <option value="campaign">Campaign</option>
            <option value="trend">Trend</option>
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="new-channel">Channel (optional)</Label>
          <Input id="new-channel" placeholder="Instagram" {...register("channel")} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="new-expiry">
            Expiry {contentType === "trend" ? "" : "(optional)"}
          </Label>
          <Input
            id="new-expiry"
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
      </div>

      {create.error ? (
        <p role="alert" className="text-sm text-destructive">
          {create.error.message}
        </p>
      ) : null}

      <Button type="submit" disabled={create.isPending} className="self-start">
        {create.isPending ? "Creating…" : "Create draft"}
      </Button>
    </form>
  );
}
