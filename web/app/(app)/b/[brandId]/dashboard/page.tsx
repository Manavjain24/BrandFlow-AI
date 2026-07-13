"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useBrand } from "@/features/brand";
import { EscalationPanel } from "@/features/content";

export default function BrandDashboardPage() {
  const { brandId } = useParams<{ brandId: string }>();
  const { data: brand } = useBrand(brandId);

  if (!brand) return null; // layout renders loading/error states

  return (
    <main className="flex flex-1 flex-col gap-6 p-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">{brand.name}</h1>
        <Badge variant="secondary">{brand.industry}</Badge>
        <Badge variant="outline">you: {brand.my_role}</Badge>
      </div>

      <EscalationPanel brandId={brand.id} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Brand profile</CardTitle>
            <CardDescription>
              {brand.completed_fields} of {brand.total_fields} fields completed
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            <p className="mb-2">
              Tone: <span className="text-foreground">{brand.tone_of_voice}</span>
            </p>
            <Link className="underline underline-offset-4" href={`/b/${brand.id}/settings`}>
              Complete your profile
            </Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Content</CardTitle>
            <CardDescription>Drafts, assignments, and media</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            <Link className="underline underline-offset-4" href={`/b/${brand.id}/content`}>
              Open the content workspace
            </Link>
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
