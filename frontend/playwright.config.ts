import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end browser tests for the HarvestAI rescue workflow.
 *
 * Prerequisites (two terminals):
 *   backend : cd backend && ..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
 *   frontend: cd frontend && npm run dev
 * Then run: cd frontend && npm run e2e
 *
 * The base URL can be overridden with E2E_BASE_URL.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 12_000 },
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1366, height: 900 },
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
