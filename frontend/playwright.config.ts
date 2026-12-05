import { defineConfig, devices } from "@playwright/test";
import { homedir } from "node:os";
import { join } from "node:path";

const baseURL = process.env.SUPPORT_M02_URL;
if (!baseURL || !/^http:\/\/127\.0\.0\.1:\d+$/.test(baseURL)) {
  throw new Error("Run browser tests through the isolated Compose gate");
}

export default defineConfig({
  testDir: "./e2e",
  testIgnore: process.env.SUPPORT_LIVE_AI_BROWSER_RESULT
    ? []
    : ["**/live-summary.spec.ts"],
  outputDir: process.env.SUPPORT_FRONTEND_ARTIFACTS ?? "test-results",
  workers: 1,
  use: {
    ...devices["Desktop Chrome"],
    baseURL,
    actionTimeout: 10_000,
    launchOptions: {
      executablePath:
        process.env.SUPPORT_CHROMIUM_PATH ??
        join(
          homedir(),
          ".cache/ms-playwright/chromium-1234/chrome-linux64/chrome",
        ),
    },
  },
});
