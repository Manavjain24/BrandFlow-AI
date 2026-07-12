"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { useForgotPassword } from "../hooks";
import { forgotPasswordSchema, type ForgotPasswordInput } from "../schemas";
import { AuthCard, FormErrorMessage } from "./auth-card";

export function ForgotPasswordForm() {
  const forgot = useForgotPassword();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ForgotPasswordInput>({ resolver: zodResolver(forgotPasswordSchema) });

  return (
    <AuthCard
      title="Reset your password"
      description="We'll email you a reset link"
      footer={
        <Link className="underline underline-offset-4" href="/login">
          Back to log in
        </Link>
      }
    >
      {forgot.isSuccess ? (
        <p role="status" className="text-sm">
          {forgot.data.message}. The link expires in 30 minutes.
        </p>
      ) : (
        <form
          noValidate
          className="flex flex-col gap-4"
          onSubmit={handleSubmit((values) => forgot.mutate(values))}
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="forgot-email">Email</Label>
            <Input
              id="forgot-email"
              type="email"
              autoComplete="email"
              aria-invalid={!!errors.email}
              aria-describedby={errors.email ? "forgot-email-error" : undefined}
              {...register("email")}
            />
            <span id="forgot-email-error">
              <FormErrorMessage message={errors.email?.message} />
            </span>
          </div>

          <FormErrorMessage message={forgot.error?.message} />

          <Button type="submit" disabled={forgot.isPending}>
            {forgot.isPending ? "Sending…" : "Send reset link"}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
