import { expect, test } from "@playwright/test";

// Needs a production build (the service worker is not registered in development):
//   npm run build; npm run start -- --port 3005; E2E_PROD=1 E2E_PORT=3005 npx playwright test e2e/offline.spec.ts
test.skip(!process.env.E2E_PROD, "needs a production build");

test("the manifest is served with installable icons", async ({ request }) => {
  const res = await request.get("/manifest.webmanifest");
  expect(res.ok()).toBe(true);
  const m = await res.json();
  expect(m.display).toBe("standalone");
  const sizes = m.icons.map((i: { sizes: string }) => i.sizes);
  expect(sizes).toEqual(expect.arrayContaining(["192x192", "512x512"]));
  for (const i of m.icons) expect((await request.get(i.src)).ok(), i.src).toBe(true);
});

test("a page that was opened still opens offline; a new one shows the offline page", async ({ page, context }) => {
  await page.goto("/en/app/learn");
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload(); // now controlled by the worker, so this copy is stored
  await page.waitForLoadState("networkidle");

  await context.setOffline(true);
  await expect(page.getByRole("status").filter({ hasText: "You're offline" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Learn" })).toBeVisible();

  await page.goto("/en/app/rewards");
  await expect(page.getByRole("heading", { name: "You're offline" })).toBeVisible();
  await context.setOffline(false);
});
