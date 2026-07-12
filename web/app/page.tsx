import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiStatus } from "@/features/health";

export default function LandingPage() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-10 px-6 py-16">
      <section className="flex max-w-2xl flex-col items-center gap-4 text-center">
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">BrandFlow AI</h1>
        <p className="text-lg text-muted-foreground">
          Publish better content, faster — while protecting your brand identity. Centralized
          approvals, deadline-aware trend content, and AI-assisted brand review for marketing
          teams.
        </p>
      </section>

      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-base">System status</CardTitle>
          <CardDescription>M1 skeleton — frontend ↔ API connectivity</CardDescription>
        </CardHeader>
        <CardContent>
          <ApiStatus />
        </CardContent>
      </Card>
    </main>
  );
}
