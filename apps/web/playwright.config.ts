import { defineConfig, devices } from "@playwright/test";

/**
 * E2E against a running stack: API on :8000, web on :3000 (see README "端到端测试").
 * Uses a locally installed Chrome when available (PLAYWRIGHT_CHROME=/path/to/chrome),
 * otherwise Playwright's bundled Chromium (`pnpm exec playwright install chromium`).
 */
const chrome = process.env.PLAYWRIGHT_CHROME;

export default defineConfig({
  testDir: "./e2e",
  testIgnore: "**/._*",
  timeout: 120_000,
  retries: 0,
  use: {
    baseURL: process.env.WEB_BASE_URL || "http://localhost:3000",
    trace: "retain-on-failure",
    ...(chrome ? { launchOptions: { executablePath: chrome } } : {}),
  },
  projects: [
    {
      name: "mobile",
      use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 }, ...(chrome ? { launchOptions: { executablePath: chrome } } : {}) },
    },
  ],
});
