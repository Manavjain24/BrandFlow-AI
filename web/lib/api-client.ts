import { getAccessToken, setAccessToken } from "@/lib/auth-token";

/**
 * All requests are same-origin ("/api/v1/...") and proxied to FastAPI by
 * Next.js rewrites (ADR-9), so the refresh cookie stays first-party.
 */

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: unknown };
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Pull the first field-level message out of a FastAPI validation payload. */
function firstValidationMessage(details: unknown): string | undefined {
  if (!Array.isArray(details) || details.length === 0) return undefined;
  const first: unknown = details[0];
  if (first && typeof first === "object" && "msg" in first) {
    return String((first as { msg: unknown }).msg);
  }
  return undefined;
}

async function toApiError(response: Response): Promise<ApiError> {
  let envelope: ErrorEnvelope = {};
  try {
    envelope = (await response.json()) as ErrorEnvelope;
  } catch {
    // Non-JSON error body (e.g. proxy failure) — fall through to generic.
  }
  return new ApiError(
    response.status,
    envelope.error?.code ?? "unknown_error",
    firstValidationMessage(envelope.error?.details) ??
      envelope.error?.message ??
      `Request failed with status ${response.status}`,
    envelope.error?.details,
  );
}

let refreshInFlight: Promise<boolean> | null = null;

async function doRefresh(): Promise<boolean> {
  try {
    const response = await fetch("/api/v1/auth/refresh", { method: "POST" });
    if (!response.ok) return false;
    const data = (await response.json()) as { access_token: string };
    setAccessToken(data.access_token);
    return true;
  } catch {
    return false;
  }
}

/** Single-flight session refresh — parallel 401s share one refresh request. */
export function refreshSession(): Promise<boolean> {
  refreshInFlight ??= doRefresh().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown | FormData;
  /** Disable the 401 → refresh → retry cycle (used by auth endpoints). */
  retryOn401?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, retryOn401 = true } = options;

  const doFetch = (): Promise<Response> => {
    const headers: Record<string, string> = { Accept: "application/json" };
    const token = getAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    const isForm = body instanceof FormData;
    // FormData sets its own multipart boundary — never override it.
    if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
    return fetch(path, {
      method,
      headers,
      body: isForm ? body : body !== undefined ? JSON.stringify(body) : undefined,
    });
  };

  let response = await doFetch();

  if (response.status === 401 && retryOn401 && (await refreshSession())) {
    response = await doFetch();
  }

  if (!response.ok) throw await toApiError(response);

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function getJson<T>(path: string): Promise<T> {
  return request<T>(path);
}

export function postJson<T>(path: string, body?: unknown, options?: RequestOptions): Promise<T> {
  return request<T>(path, { ...options, method: "POST", body });
}

export function patchJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, { method: "PATCH", body });
}

export function putJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, { method: "PUT", body });
}

export function postForm<T>(path: string, form: FormData): Promise<T> {
  return request<T>(path, { method: "POST", body: form });
}

export async function deleteRequest(path: string): Promise<void> {
  await request<unknown>(path, { method: "DELETE" });
}
