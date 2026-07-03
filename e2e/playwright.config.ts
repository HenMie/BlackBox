import { defineConfig, devices } from "@playwright/test";
import fs from "fs";
import path from "path";

function loadLocalEnv() {
  const envPath = path.resolve(__dirname, "..", ".env.dev");
  if (!fs.existsSync(envPath)) return;

  const lines = fs.readFileSync(envPath, "utf8").split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;

    const idx = line.indexOf("=");
    if (idx <= 0) continue;

    const key = line.slice(0, idx).trim();
    let value = line.slice(idx + 1).trim();

    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }

    if (!process.env[key]) {
      process.env[key] = value;
    }
  }
}

loadLocalEnv();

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
      command:
        "cd .. && make dev-infra && make dev-migrate && " +
        "(trap 'for pid in $(jobs -pr); do kill \"$pid\"; done' INT TERM EXIT; " +
        "make dev-rust-api & " +
        "make dev-rust-memory-writeback-worker & " +
        "make dev-rust-memory-rebuild-worker & " +
        "wait)",
      url: "http://localhost:8080/health",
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
