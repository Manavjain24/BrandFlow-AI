"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/features/auth";

export default function DashboardPage() {
  const { user } = useAuth();

  return (
    <main className="flex flex-1 flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Welcome{user ? `, ${user.name}` : ""}
        </h1>
        <p className="text-sm text-muted-foreground">
          Your content workspace. Brands, content, and approvals arrive in the next milestones.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Brand workspace</CardTitle>
            <CardDescription>Coming in M4</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Define your brand&apos;s voice, audience, and guardrails.
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Content</CardTitle>
            <CardDescription>Coming in M5</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Draft, assign, and manage every piece in one place.
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Approvals</CardTitle>
            <CardDescription>Coming in M6</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            One queue, full history, no more chat-thread feedback.
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
