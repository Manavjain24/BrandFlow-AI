"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { useLogin } from "../hooks";
import { loginSchema, type LoginInput } from "../schemas";
import { AuthCard, FormErrorMessage } from "./auth-card";

export function LoginForm() {
  const login = useLogin();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginInput>({ resolver: zodResolver(loginSchema) });

  return (
    <AuthCard
      title="Log in"
      description="Welcome back to BrandFlow AI"
      footer={
        <>
          <Link className="underline underline-offset-4" href="/forgot-password">
            Forgot your password?
          </Link>
          <span>
            No account yet?{" "}
            <Link className="underline underline-offset-4" href="/signup">
              Sign up
            </Link>
          </span>
          <span className="text-xs">
            Exploring? Try the seeded demo:{" "}
            <code className="rounded bg-muted px-1">manager@brandflow.demo</code> /{" "}
            <code className="rounded bg-muted px-1">demo-pass-123</code>
          </span>
        </>
      }
    >
      <form
        noValidate
        className="flex flex-col gap-4"
        onSubmit={handleSubmit((values) => login.mutate(values))}
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="login-email">Email</Label>
          <Input
            id="login-email"
            type="email"
            autoComplete="email"
            aria-invalid={!!errors.email}
            aria-describedby={errors.email ? "login-email-error" : undefined}
            {...register("email")}
          />
          <span id="login-email-error">
            <FormErrorMessage message={errors.email?.message} />
          </span>
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="login-password">Password</Label>
          <Input
            id="login-password"
            type="password"
            autoComplete="current-password"
            aria-invalid={!!errors.password}
            aria-describedby={errors.password ? "login-password-error" : undefined}
            {...register("password")}
          />
          <span id="login-password-error">
            <FormErrorMessage message={errors.password?.message} />
          </span>
        </div>

        <FormErrorMessage message={login.error?.message} />

        <Button type="submit" disabled={login.isPending}>
          {login.isPending ? "Logging in…" : "Log in"}
        </Button>
      </form>
    </AuthCard>
  );
}
