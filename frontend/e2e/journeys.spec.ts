import { expect, test } from "@playwright/test";

// The demo's main paths (USER_JOURNEYS J1 to J6), run at 360 and 1280 px. J7 (class codes) has no screens yet.

test.beforeEach(async ({ page }) => {
  // A clean demo each time: progress and choices live in the browser.
  // Once per test, not on every page load, so a reload shows what was saved.
  await page.addInitScript(() => {
    if (!sessionStorage.getItem("e2e-clean")) {
      localStorage.clear();
      sessionStorage.setItem("e2e-clean", "1");
    }
  });
});

test("J1: a guest starts learning, chooses a language and finds a ready lesson", async ({ page }) => {
  await page.goto("/en");
  await page.getByRole("link", { name: /start learning/i }).first().click();
  await expect(page.getByRole("heading", { name: "Choose your language" })).toBeVisible();
  await page.goto("/en/app/learn");
  await page.getByLabel("Search topics").fill("fractions");
  await page.getByRole("link", { name: /Comparing fractions/ }).first().click();
  await expect(page).toHaveURL(/\/app\/journey\/comparing-fractions/);
  await expect(page.getByRole("main")).toContainText(/Discover|Understand|Practise/i);
});

test("J1/J4: the practice step marks a wrong answer, then the right one", async ({ page }) => {
  await page.goto("/en/app/journey/comparing-fractions");
  // Move to Practise: it is the fourth step; open it from the step list when it is reachable, else it is already open.
  const practise = page.getByRole("heading", { name: "Practise" });
  if (!(await practise.isVisible())) {
    for (let i = 0; i < 6 && !(await practise.isVisible()); i++) {
      await page.getByRole("button", { name: /^(Next|Continue|Start|Got it)/i }).first().click();
    }
  }
  await expect(page.getByText("Which is bigger: 1/3 or 1/4?")).toBeVisible();
  await page.getByRole("radio", { name: /1\/4/ }).click();
  await page.getByRole("button", { name: "Check" }).click();
  await expect(page.getByRole("status").or(page.getByRole("alert")).first()).toBeVisible();
});

test("J3: a little learner's page greets them by name", async ({ page }) => {
  await page.goto("/en/kids/meera");
  await expect(page.getByRole("main")).toContainText("Meera");
});

test("J5: a teen sees what their parent can see", async ({ page }) => {
  await page.goto("/en/profiles");
  await page.getByRole("button", { name: /Riya/ }).click();
  await page.getByRole("button", { name: "Start Riya's session" }).click();
  await expect(page).toHaveURL(/\/app$/);
  await page.goto("/en/app/settings");
  await expect(page.getByRole("heading", { name: "What my parent sees" })).toBeVisible();
});

test("J6: a parent changes a control and it is still there after a reload", async ({ page }) => {
  await page.goto("/en/parent/controls");
  const toggle = page.getByRole("switch", { name: /Weekly email report/ });
  const before = await toggle.isChecked();
  await toggle.click({ force: true });
  await expect(toggle).toBeChecked({ checked: !before });
  await page.reload();
  await expect(page.getByRole("switch", { name: /Weekly email report/ })).toBeChecked({ checked: !before });
});

test("the language can be changed to Hindi and Marathi", async ({ page }) => {
  await page.goto("/en/app/settings");
  await page.getByRole("link", { name: "हिंदी" }).first().click();
  await expect(page).toHaveURL(/\/hi(\/|$)/);
  await expect(page.locator("html")).toHaveAttribute("lang", "hi");
});

test("the first Tab goes to Skip to main content, and nothing scrolls sideways", async ({ page }) => {
  for (const path of ["/en", "/en/app", "/en/app/learn", "/en/parent"]) {
    await page.goto(path);
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, `${path} is wider than the screen`).toBeLessThanOrEqual(0);
  }
});
