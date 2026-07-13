"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { TagInput } from "@/components/ui/tag-input";
import { Textarea } from "@/components/ui/textarea";

import { brandFormSchema, emptyBrandForm, type BrandFormInput } from "../schemas";

interface BrandFormProps {
  defaultValues?: BrandFormInput;
  submitLabel: string;
  pendingLabel: string;
  isPending: boolean;
  errorMessage?: string;
  successMessage?: string;
  readOnly?: boolean;
  onSubmit: (values: BrandFormInput) => void;
}

interface FieldProps {
  id: string;
  label: string;
  error?: string;
  children: React.ReactNode;
  hint?: string;
}

function Field({ id, label, error, hint, children }: FieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}

const TAG_FIELDS = [
  ["forbidden_words", "Forbidden words", "Words this brand must never publish"],
  ["preferred_ctas", "Preferred CTAs", "Calls to action the AI review favors"],
  ["competitors", "Competitors", ""],
  ["products", "Products", ""],
  ["services", "Services", ""],
] as const;

const TEXT_FIELDS = [
  ["mission", "Mission"],
  ["vision", "Vision"],
  ["personality", "Brand personality"],
  ["positioning", "Brand positioning"],
  ["usp", "USP"],
  ["guidelines", "Brand guidelines"],
] as const;

export function BrandForm({
  defaultValues,
  submitLabel,
  pendingLabel,
  isPending,
  errorMessage,
  successMessage,
  readOnly = false,
  onSubmit,
}: BrandFormProps) {
  const {
    register,
    control,
    handleSubmit,
    formState: { errors },
  } = useForm<BrandFormInput>({
    resolver: zodResolver(brandFormSchema),
    defaultValues: defaultValues ?? emptyBrandForm,
  });

  return (
    <form noValidate className="flex flex-col gap-6" onSubmit={handleSubmit(onSubmit)}>
      <fieldset disabled={readOnly || isPending} className="flex flex-col gap-4">
        <Field id="brand-name" label="Brand name" error={errors.name?.message}>
          <Input id="brand-name" {...register("name")} aria-invalid={!!errors.name} />
        </Field>
        <Field id="brand-industry" label="Industry" error={errors.industry?.message}>
          <Input id="brand-industry" {...register("industry")} aria-invalid={!!errors.industry} />
        </Field>
        <Field
          id="brand-audience"
          label="Target audience"
          error={errors.target_audience?.message}
        >
          <Textarea
            id="brand-audience"
            rows={2}
            {...register("target_audience")}
            aria-invalid={!!errors.target_audience}
          />
        </Field>
        <Field id="brand-tone" label="Tone of voice" error={errors.tone_of_voice?.message}>
          <Textarea
            id="brand-tone"
            rows={2}
            {...register("tone_of_voice")}
            aria-invalid={!!errors.tone_of_voice}
          />
        </Field>

        <details className="rounded-lg border p-4">
          <summary className="cursor-pointer text-sm font-medium">
            Brand identity <span className="text-muted-foreground">(optional)</span>
          </summary>
          <div className="mt-4 flex flex-col gap-4">
            {TEXT_FIELDS.map(([field, label]) => (
              <Field
                key={field}
                id={`brand-${field}`}
                label={label}
                error={errors[field]?.message}
              >
                <Textarea id={`brand-${field}`} rows={2} {...register(field)} />
              </Field>
            ))}
          </div>
        </details>

        <details className="rounded-lg border p-4">
          <summary className="cursor-pointer text-sm font-medium">
            Content rules &amp; market <span className="text-muted-foreground">(optional)</span>
          </summary>
          <div className="mt-4 flex flex-col gap-4">
            {TAG_FIELDS.map(([field, label, hint]) => (
              <Field
                key={field}
                id={`brand-${field}`}
                label={label}
                hint={hint || undefined}
                error={errors[field]?.message}
              >
                <Controller
                  control={control}
                  name={field}
                  render={({ field: controller }) => (
                    <TagInput
                      id={`brand-${field}`}
                      value={controller.value}
                      onChange={controller.onChange}
                      disabled={readOnly || isPending}
                    />
                  )}
                />
              </Field>
            ))}
          </div>
        </details>
      </fieldset>

      {errorMessage ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage}
        </p>
      ) : null}
      {successMessage ? (
        <p role="status" className="text-sm text-green-600 dark:text-green-400">
          {successMessage}
        </p>
      ) : null}

      {!readOnly && (
        <Button type="submit" disabled={isPending} className="self-start">
          {isPending ? pendingLabel : submitLabel}
        </Button>
      )}
    </form>
  );
}
