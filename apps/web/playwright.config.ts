import { defineConfig } from "@playwright/test";

/** Runs against a production build (`pnpm build`) and the services of infra/docker-compose.yml. */
export default defineConfig({
  testDir: "e2e",
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: { baseURL: "http://localhost:3000" },
  webServer: {
    command: "node node_modules/next/dist/bin/next start",
    url: "http://localhost:3000",
    // Says that this production build runs on a development computer (lib/turnstile.ts).
    env: { SITE_URL: "http://localhost:3000" },
    reuseExistingServer: !process.env.CI,
  },
});
