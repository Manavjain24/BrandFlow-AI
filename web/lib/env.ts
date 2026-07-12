/**
 * Typed access to public environment variables (SEC-7).
 * NEXT_PUBLIC_* values are inlined at build time, so they must be
 * referenced statically. Fail fast when missing.
 */
const apiUrl = process.env.NEXT_PUBLIC_API_URL;

if (!apiUrl) {
  throw new Error(
    "NEXT_PUBLIC_API_URL is not set. Copy web/.env.example to web/.env.local and fill it in.",
  );
}

export const env = {
  apiUrl: apiUrl.replace(/\/$/, ""),
} as const;
