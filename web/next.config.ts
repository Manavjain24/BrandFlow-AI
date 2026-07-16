import type { NextConfig } from "next";

// Server-side base URL of the FastAPI backend (never exposed to the browser).
const API_URL = process.env.API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // ADR-9: the browser only ever talks to this (Next.js) origin; API calls are
  // proxied server-side. This keeps the refresh cookie first-party — a
  // cross-site cookie (Vercel ↔ Render) would be blocked by Safari and by
  // SameSite=Strict.
  async rewrites() {
    return [
      { source: "/api/v1/:path*", destination: `${API_URL}/api/v1/:path*` },
      { source: "/health", destination: `${API_URL}/health` },
    ];
  },
  // Baseline security headers on every response (NFR: Security).
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
