import { defineConfig, devices } from "@playwright/test";
const database =
  process.env.TEST_DATABASE_URL || process.env.DATABASE_URL || "";
const databaseName = database ? new URL(database).pathname.slice(1) : "";
if (!databaseName.startsWith("fitness_") || !databaseName.endsWith("_test"))
  throw new Error(
    "Browser tests require an isolated fitness_*_test database URL.",
  );
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:5184",
    trace: "retain-on-failure",
    channel: process.env.PLAYWRIGHT_CHANNEL,
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    {
      name: "phone",
      use: { ...devices["iPhone 13"], defaultBrowserType: "chromium" },
    },
  ],
  webServer: [
    {
      command:
        "../backend/.venv/bin/uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8011",
      url: "http://127.0.0.1:8011/api/v1/ready",
      env: {
        DATABASE_URL: database,
        APP_ENV: "development",
        FRONTEND_ORIGIN: "http://127.0.0.1:5184",
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "npx vite --host 127.0.0.1 --port 5184",
      url: "http://127.0.0.1:5184",
      env: { FITNESS_PROXY_TARGET: "http://127.0.0.1:8011" },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
