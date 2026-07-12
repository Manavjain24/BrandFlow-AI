"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { useSignup } from "../hooks";
import { signupSchema, type SignupInput } from "../schemas";
import { AuthCard, FormErrorMessage } from "./auth-card";

export function SignupForm() {
  const signup = useSignup();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SignupInput>({ resolver: zodResolver(signupSchema) });

  return (
    <AuthCard
      title="Create your account"
      description="Publish better content, faster"
      footer={
        <span>
          Already have an account?{" "}
          <Link className="underline underline-offset-4" href="/login">
            Log in
          </Link>
        </span>
      }
    >
      <form
        noValidate
        className="flex flex-col gap-4"
        onSubmit={handleSubmit((values) => signup.mutate(values))}
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="signup-name">Name</Label>
          <Input
            id="signup-name"
            autoComplete="name"
            aria-invalid={!!errors.name}
            aria-describedby={errors.name ? "signup-name-error" : undefined}
            {...register("name")}
          />
          <span id="signup-name-error">
            <FormErrorMessage message={errors.name?.message} />
          </span>
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="signup-email">Email</Label>
          <Input
            id="signup-email"
            type="email"
            autoComplete="email"
            aria-invalid={!!errors.email}
            aria-describedby={errors.email ? "signup-email-error" : undefined}
            {...register("email")}
          />
          <span id="signup-email-error">
            <FormErrorMessage message={errors.email?.message} />
          </span>
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="signup-password">Password</Label>
          <Input
            id="signup-password"
            type="password"
            autoComplete="new-password"
            aria-invalid={!!errors.password}
            aria-describedby="signup-password-hint signup-password-error"
            {...register("password")}
          />
          <p id="signup-password-hint" className="text-xs text-muted-foreground">
            At least 8 characters, with a letter and a digit.
          </p>
          <span id="signup-password-error">
            <FormErrorMessage message={errors.password?.message} />
          </span>
        </div>

        <FormErrorMessage message={signup.error?.message} />

        <Button type="submit" disabled={signup.isPending}>
          {signup.isPending ? "Creating account…" : "Sign up"}
        </Button>
      </form>
    </AuthCard>
  );
}
