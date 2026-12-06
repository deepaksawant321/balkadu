import { defineConfig } from "@playwright/test";

// End-to-end checks run against the demo build (no backend needed). They use the Chrome already on the
// machine (`channel: "chrome"`), so no browser download is needed. Each test runs at a phone and a desktop width.
const PORT = Number(process.env.E2E_PORT ?? 3000);

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: true,
  // The first page compile on a cold dev server can be slow enough to fail one test; one retry in CI covers it.
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: `http://localhost:${PORT}`, channel: "chrome", trace: "retain-on-failure" },
  projects: [
    { name: "phone-360", use: { viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true } },
    { name: "desktop-1280", use: { viewport: { width: 1280, height: 800 } } },
  ],
  webServer: { command: `npm run dev -- --port ${PORT}`, url: `http://localhost:${PORT}/en`, reuseExistingServer: !process.env.CI, timeout: 120_000 },
});
