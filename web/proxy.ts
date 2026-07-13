import { NextResponse, type NextRequest } from "next/server";

// UX-level redirects based on the session marker cookie set by the API.
// This is a hint, not security — the API authorizes every request, and the
// (app) layout re-checks the real session (FR-AUTH-3).
const SESSION_MARKER = "brandflow_session";

const AUTH_PAGES = ["/login", "/signup", "/forgot-password", "/reset-password"];

const PROTECTED_PREFIXES = ["/dashboard", "/b/", "/brands"];

export function proxy(request: NextRequest) {
  const hasSession = request.cookies.has(SESSION_MARKER);
  const { pathname } = request.nextUrl;

  if (!hasSession && PROTECTED_PREFIXES.some((prefix) => pathname.startsWith(prefix))) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  if (hasSession && AUTH_PAGES.some((page) => pathname.startsWith(page))) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/b/:path*",
    "/brands/:path*",
    "/login",
    "/signup",
    "/forgot-password",
    "/reset-password",
  ],
};
