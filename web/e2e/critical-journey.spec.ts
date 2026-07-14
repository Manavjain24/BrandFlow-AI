import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/**
 * The critical user journey (acceptance_criteria.md §9): a new account goes
 * from signup all the way to a published piece, and the analytics surface
 * reflects it. Also runs an axe accessibility scan on the key pages (NFR-4).
 *
 * Uses a unique email per run so it is self-contained and safe to run against
 * a shared dev database without colliding with prior runs or the seed.
 */

const PASSWORD = "e2e-pass-123";

async function expectNoSeriousA11y(page: Page, context: string): Promise<void> {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  const serious = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  expect(serious, `a11y violations on ${context}: ${JSON.stringify(serious, null, 2)}`).toEqual(
    [],
  );
}

test("signup → brand → content → submit → AI review → approve → publish → analytics", async ({
  page,
}) => {
  const email = `e2e+${Date.now()}@example.com`;

  // --- Signup -------------------------------------------------------------
  await page.goto("/signup");
  await expectNoSeriousA11y(page, "signup");
  await page.fill("#signup-name", "E2E Tester");
  await page.fill("#signup-email", email);
  await page.fill("#signup-password", PASSWORD);
  await page.getByRole("button", { name: "Sign up" }).click();

  // First login with no brands → onboarding.
  await page.waitForURL(/\/brands\/new/, { timeout: 20_000 });
  await expectNoSeriousA11y(page, "brand onboarding");

  // --- Create brand -------------------------------------------------------
  await page.fill("#brand-name", "E2E Studio");
  await page.fill("#brand-industry", "Marketing");
  await page.fill("#brand-audience", "Founders and marketers");
  await page.fill("#brand-tone", "Direct and warm");
  await page.getByRole("button", { name: "Create brand" }).click();

  await page.waitForURL(/\/b\/[0-9a-f-]+\/dashboard/, { timeout: 20_000 });
  await expectNoSeriousA11y(page, "brand dashboard");
  const brandUrl = new URL(page.url());
  const brandId = brandUrl.pathname.split("/")[2];

  // --- Create content (title + type; body is filled in the editor) --------
  await page.goto(`/b/${brandId}/content/new`);
  await page.fill("#new-title", "Launch announcement");
  await page.getByRole("button", { name: "Create draft" }).click();

  // Land on the editor for the new item, then write the body.
  await page.waitForURL(/\/content\/[0-9a-f-]+$/, { timeout: 20_000 });
  await expectNoSeriousA11y(page, "content editor");
  await page.fill(
    "#content-body",
    "We are thrilled to introduce our new product to the world today. Come and see what we built.",
  );
  await page.getByRole("button", { name: "Save" }).click();

  // --- Submit for review → AI review appears ------------------------------
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(page.getByText("In review").first()).toBeVisible({ timeout: 20_000 });
  // The advisory AI review renders for the submitted version.
  await expect(page.getByText("AI brand review").first()).toBeVisible({ timeout: 20_000 });

  // --- Approve, then publish ---------------------------------------------
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Approved").first()).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByText("Published").first()).toBeVisible({ timeout: 20_000 });

  // --- Analytics reflects the published item ------------------------------
  await page.goto(`/b/${brandId}/analytics`);
  await expect(page.getByRole("heading", { name: "Analytics" })).toBeVisible();
  await expect(page.getByText("Publishing speed")).toBeVisible({ timeout: 20_000 });
  await expectNoSeriousA11y(page, "analytics");
});
