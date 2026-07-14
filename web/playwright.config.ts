import { defineConfig, devices } from "@playwright/test";

/**
 * E2E config for the critical user journey (NFR-9).
 *
 * Servers are started outside Playwright (CI job / local shell) for reliable
 * cross-platform startup — the API needs its Python venv and the web app its
 * rewrite proxy. Point the tests at them via env; both default to local ports.
 */
const WEB_URL = process.env.E2E_WEB_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: WEB_URL,
    trace: "on-first-retry",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
