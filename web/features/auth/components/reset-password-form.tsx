"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { useResetPassword } from "../hooks";
import { resetPasswordSchema, type ResetPasswordInput } from "../schemas";
import { AuthCard, FormErrorMessage } from "./auth-card";

export function ResetPasswordForm() {
  const token = useSearchParams().get("token") ?? "";
  const reset = useResetPassword(token);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetPasswordInput>({ resolver: zodResolver(resetPasswordSchema) });

  if (!token) {
    return (
      <AuthCard title="Invalid link" description="This reset link is incomplete">
        <p className="text-sm">
          Request a new link from the{" "}
          <Link className="underline underline-offset-4" href="/forgot-password">
            forgot password page
          </Link>
          .
        </p>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Choose a new password"
      description="Resetting logs out all existing sessions"
      footer={
        <Link className="underline underline-offset-4" href="/login">
          Back to log in
        </Link>
      }
    >
      {reset.isSuccess ? (
        <p role="status" className="text-sm">
          {reset.data.message}.{" "}
          <Link className="underline underline-offset-4" href="/login">
            Log in now
          </Link>
          .
        </p>
      ) : (
        <form
          noValidate
          className="flex flex-col gap-4"
          onSubmit={handleSubmit((values) => reset.mutate(values.password))}
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="reset-password">New password</Label>
            <Input
              id="reset-password"
              type="password"
              autoComplete="new-password"
              aria-invalid={!!errors.password}
              aria-describedby={errors.password ? "reset-password-error" : undefined}
              {...register("password")}
            />
            <span id="reset-password-error">
              <FormErrorMessage message={errors.password?.message} />
            </span>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="reset-confirm">Confirm password</Label>
            <Input
              id="reset-confirm"
              type="password"
              autoComplete="new-password"
              aria-invalid={!!errors.confirmPassword}
              aria-describedby={errors.confirmPassword ? "reset-confirm-error" : undefined}
              {...register("confirmPassword")}
            />
            <span id="reset-confirm-error">
              <FormErrorMessage message={errors.confirmPassword?.message} />
            </span>
          </div>

          <FormErrorMessage message={reset.error?.message} />

          <Button type="submit" disabled={reset.isPending}>
            {reset.isPending ? "Updating…" : "Update password"}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
