"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";

import * as authApi from "./api";
import type { ForgotPasswordInput, LoginInput, SignupInput } from "./schemas";
import { useAuth } from "./store";

/** Only allow internal redirect targets (no open redirects). */
function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
}

export function useLogin() {
  const { startSession } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();

  return useMutation({
    mutationFn: (input: LoginInput) => authApi.login(input),
    onSuccess: (data) => {
      startSession(data.user, data.access_token);
      router.push(safeNext(searchParams.get("next")));
    },
  });
}

export function useSignup() {
  const { startSession } = useAuth();
  const router = useRouter();

  return useMutation({
    mutationFn: (input: SignupInput) => authApi.signup(input),
    onSuccess: (data) => {
      startSession(data.user, data.access_token);
      router.push("/dashboard");
    },
  });
}

export function useLogout() {
  const { endSession } = useAuth();
  const router = useRouter();

  return useMutation({
    mutationFn: () => authApi.logout(),
    onSettled: () => {
      // Local session ends even if the network call failed.
      endSession();
      router.push("/login");
    },
  });
}

export function useForgotPassword() {
  return useMutation({
    mutationFn: (input: ForgotPasswordInput) => authApi.forgotPassword(input),
  });
}

export function useResetPassword(token: string) {
  return useMutation({
    mutationFn: (password: string) => authApi.resetPassword(token, password),
  });
}
