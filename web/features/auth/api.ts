import { getJson, postJson } from "@/lib/api-client";

import type { ForgotPasswordInput, LoginInput, SignupInput } from "./schemas";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  user: AuthUser;
}

export interface MessageResponse {
  message: string;
}

export function login(input: LoginInput): Promise<AuthResponse> {
  return postJson<AuthResponse>("/api/v1/auth/login", input, { retryOn401: false });
}

export function signup(input: SignupInput): Promise<AuthResponse> {
  return postJson<AuthResponse>("/api/v1/auth/signup", input, { retryOn401: false });
}

export function logout(): Promise<MessageResponse> {
  return postJson<MessageResponse>("/api/v1/auth/logout", undefined, { retryOn401: false });
}

export function forgotPassword(input: ForgotPasswordInput): Promise<MessageResponse> {
  return postJson<MessageResponse>("/api/v1/auth/forgot-password", input, { retryOn401: false });
}

export function resetPassword(token: string, password: string): Promise<MessageResponse> {
  return postJson<MessageResponse>(
    "/api/v1/auth/reset-password",
    { token, password },
    { retryOn401: false },
  );
}

export function fetchCurrentUser(): Promise<AuthUser> {
  return getJson<AuthUser>("/api/v1/auth/me");
}
