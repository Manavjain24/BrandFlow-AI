import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiStatus } from "@/features/health";

export default function LandingPage() {
  return (
    <>
      <header className="flex items-center justify-between px-6 py-4">
        <span className="font-semibold">BrandFlow AI</span>
        <nav className="flex items-center gap-2">
          <Button variant="ghost" nativeButton={false} render={<Link href="/login" />}>
            Log in
          </Button>
          <Button nativeButton={false} render={<Link href="/signup" />}>
            Sign up
          </Button>
        </nav>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center gap-10 px-6 py-16">
        <section className="flex max-w-2xl flex-col items-center gap-4 text-center">
          <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">BrandFlow AI</h1>
          <p className="text-lg text-muted-foreground">
            Publish better content, faster — while protecting your brand identity. Centralized
            approvals, deadline-aware trend content, and AI-assisted brand review for marketing
            teams.
          </p>
          <Button size="lg" nativeButton={false} render={<Link href="/signup" />}>
            Get started
          </Button>
        </section>

        <Card className="w-full max-w-sm">
          <CardHeader>
            <CardTitle className="text-base">System status</CardTitle>
            <CardDescription>Frontend ↔ API connectivity</CardDescription>
          </CardHeader>
          <CardContent>
            <ApiStatus />
          </CardContent>
        </Card>
      </main>
    </>
  );
}
