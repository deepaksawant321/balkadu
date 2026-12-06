import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Every screen a person can reach in the demo, scanned with axe at both widths.
const PAGES = [
  "/en",
  "/en/start",
  "/en/signin",
  "/en/profiles",
  "/en/app",
  "/en/app/learn",
  "/en/app/skills",
  "/en/app/rewards",
  "/en/app/settings",
  "/en/app/journey/comparing-fractions",
  "/en/parent",
  "/en/parent/reports",
  "/en/parent/controls",
  "/en/parent/add-child",
];

for (const path of PAGES) {
  test(`no accessibility violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    expect(
      violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} × ${v.help}\n  ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join("\n  ")}`),
    ).toEqual([]);
  });
}
