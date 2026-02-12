import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 120_000,
  expect: {
    timeout: 20_000,
  },
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 1 : 2,
  reporter: [["html", { open: "never" }], ["list"]],

  use: {
    baseURL: "http://localhost:3000",
    actionTimeout: 20_000,
    navigationTimeout: 45_000,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },

  projects: [
    {
      name: "chromium",
      testIgnore: "**/full-flow.spec.ts",
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "full-flow",
      testMatch: "**/full-flow.spec.ts",
      retries: 0,
      use: { ...devices["Desktop Chrome"] },
    },
  ],

  webServer: [
    {
      command: "docker compose -f ../docker-compose.dev.yml up -d",
      cwd: __dirname,
      reuseExistingServer: true,
    },
    {
      command: "cd ..\\backend && .venv\\Scripts\\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000",
      url: "http://localhost:8000/health",
      reuseExistingServer: true,
      timeout: 120_000,
    },
    {
      command: "cd ../frontend && npm run dev",
      url: "http://localhost:3000",
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
