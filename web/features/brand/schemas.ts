import { z } from "zod";

// Mirrors api/app/schemas/brand.py (SEC-4: server is authoritative).
const tagList = z
  .array(z.string().trim().min(1).max(60))
  .max(50)
  .refine(
    (items) => new Set(items.map((item) => item.toLowerCase())).size === items.length,
    "Duplicate entries are not allowed",
  );

const optionalText = (max: number) =>
  z
    .string()
    .max(max)
    .transform((value) => (value.trim() === "" ? null : value))
    .nullable();

export const brandFormSchema = z.object({
  // Required core (FR-BRAND-1).
  name: z.string().trim().min(1, "Name is required").max(120),
  industry: z.string().trim().min(1, "Industry is required").max(120),
  target_audience: z.string().trim().min(1, "Target audience is required").max(2000),
  tone_of_voice: z.string().trim().min(1, "Tone of voice is required").max(2000),
  // Optional extended profile (FR-BRAND-2) — never blocks saving.
  mission: optionalText(2000),
  vision: optionalText(2000),
  personality: optionalText(2000),
  guidelines: optionalText(5000),
  positioning: optionalText(2000),
  usp: optionalText(2000),
  competitors: tagList,
  products: tagList,
  services: tagList,
  forbidden_words: tagList,
  preferred_ctas: tagList,
});

export type BrandFormInput = z.infer<typeof brandFormSchema>;

export const emptyBrandForm: BrandFormInput = {
  name: "",
  industry: "",
  target_audience: "",
  tone_of_voice: "",
  mission: null,
  vision: null,
  personality: null,
  guidelines: null,
  positioning: null,
  usp: null,
  competitors: [],
  products: [],
  services: [],
  forbidden_words: [],
  preferred_ctas: [],
};

export const inviteSchema = z.object({
  email: z.email("Enter a valid email address"),
  role: z.enum(["admin", "manager", "creator"]),
});

export type InviteInput = z.infer<typeof inviteSchema>;
