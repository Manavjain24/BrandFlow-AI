"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

import { useVersion, useVersions } from "../hooks";

/** Version history (FR-APPR-7): snapshot list, each openable read-only. */
export function VersionsPanel({ contentId }: { contentId: string }) {
  const versions = useVersions(contentId);
  const [openId, setOpenId] = useState<string | null>(null);
  const openVersion = useVersion(contentId, openId);

  if (versions.isPending || versions.isError || versions.data.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Versions</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-muted-foreground">
            {versions.isError
              ? "Could not load versions."
              : versions.isPending
                ? "Loading…"
                : "Snapshots appear when content is submitted for review."}
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Versions</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        <ul className="flex flex-col gap-1.5">
          {versions.data.map((version) => (
            <li key={version.id} className="flex items-center gap-2 text-xs">
              <span className="font-medium">v{version.version_number}</span>
              <span className="flex-1 truncate text-muted-foreground">{version.title}</span>
              <Button
                variant="ghost"
                size="xs"
                onClick={() => setOpenId(openId === version.id ? null : version.id)}
              >
                {openId === version.id ? "Close" : "View"}
              </Button>
            </li>
          ))}
        </ul>

        {openId ? (
          <div className="rounded-md border bg-muted/30 p-3">
            {openVersion.isPending ? (
              <p className="text-xs text-muted-foreground">Loading snapshot…</p>
            ) : openVersion.isError ? (
              <p role="alert" className="text-xs text-destructive">
                Could not load this version.
              </p>
            ) : (
              <>
                <p className="text-xs font-medium">
                  v{openVersion.data.version_number} · {openVersion.data.title}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  by {openVersion.data.created_by_name}
                </p>
                <p className="mt-2 text-xs whitespace-pre-wrap">{openVersion.data.body}</p>
                {openVersion.data.attachments_manifest.length > 0 ? (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Media: {openVersion.data.attachments_manifest.map((a) => a.file_name).join(", ")}
                  </p>
                ) : null}
              </>
            )}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
