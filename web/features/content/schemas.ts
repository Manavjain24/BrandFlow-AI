import { z } from "zod";

// Mirrors api/app/schemas/content.py (SEC-4: server is authoritative).
const base = z.object({
  title: z.string().trim().min(1, "Title is required").max(200),
  body: z.string().max(50_000),
  content_type: z.enum(["evergreen", "campaign", "trend"]),
  channel: z
    .string()
    .max(50)
    .transform((value) => (value.trim() === "" ? null : value))
    .nullable(),
  // datetime-local input value ("YYYY-MM-DDTHH:mm") or empty.
  expiry_local: z.string(),
});

export const contentFormSchema = base.superRefine((data, ctx) => {
  if (data.content_type === "trend") {
    if (!data.expiry_local) {
      ctx.addIssue({
        code: "custom",
        path: ["expiry_local"],
        message: "Trend content needs an expiry date",
      });
    } else if (new Date(data.expiry_local).getTime() <= Date.now()) {
      ctx.addIssue({
        code: "custom",
        path: ["expiry_local"],
        message: "Expiry must be in the future",
      });
    }
  }
});

export type ContentFormInput = z.infer<typeof contentFormSchema>;

/** datetime-local value → ISO string (or null). */
export function expiryToIso(local: string): string | null {
  return local ? new Date(local).toISOString() : null;
}

/** ISO string → datetime-local value in the user's timezone. */
export function isoToLocal(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
