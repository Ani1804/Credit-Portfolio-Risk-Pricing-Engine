import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

const ROUTES = [
  { path: "/", name: "overview" }, { path: "/portfolio/", name: "portfolio" }, { path: "/pricer/", name: "pricer" },
  { path: "/frontier/", name: "frontier" }, { path: "/pricing/", name: "pricing" }, { path: "/stress/", name: "stress" },
  { path: "/ifrs9/", name: "ifrs9" }, { path: "/models/", name: "models" }, { path: "/methodology/", name: "methodology" },
];
const SHOTS = path.join(__dirname, "screenshots", process.env.SHOT_ROUND ?? "latest");

async function ready(page: Page) {
  await page.waitForLoadState("networkidle");
  await expect(page.locator("h1")).toBeVisible();
  await expect(page.locator("[aria-busy='true']")).toHaveCount(0);
  await page.waitForTimeout(400); // chart entry settle
}

for (const r of ROUTES) {
  test(`${r.name} loads without console errors`, async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(r.path);
    await ready(page);
    expect(errors).toEqual([]);
    await expect(page.locator("main")).not.toContainText("could not load");
  });
}

test("pricer presets produce a valid PD and a decision", async ({ page }) => {
  await page.goto("/pricer/");
  await ready(page);
  for (const label of ["Low risk", "Medium risk", "High risk"]) {
    await page.getByRole("button", { name: label }).click();
    await page.waitForTimeout(400);
    const result = page.locator("[aria-live='polite']");
    await expect(result).toContainText(/Approve|Decline/);
    const pdText = await result.getByText("Probability of default").locator("xpath=following-sibling::div[1]").innerText();
    const pd = parseFloat(pdText);
    expect(pd).toBeGreaterThan(0);
    expect(pd).toBeLessThan(100);
  }
  const low = await (async () => {
    await page.getByRole("button", { name: "Low risk" }).click();
    await page.waitForTimeout(400);
    return parseFloat(await page.locator("[aria-live='polite']").getByText("Probability of default").locator("xpath=following-sibling::div[1]").innerText());
  })();
  await page.getByRole("button", { name: "High risk" }).click();
  await page.waitForTimeout(400);
  const high = parseFloat(await page.locator("[aria-live='polite']").getByText("Probability of default").locator("xpath=following-sibling::div[1]").innerText());
  expect(high).toBeGreaterThan(low);
});

test("pricer shows field errors for invalid input", async ({ page }) => {
  await page.goto("/pricer/");
  await ready(page);
  await page.getByLabel("Annual income (USD)").fill("abc");
  await page.waitForTimeout(400);
  await expect(page.getByText("Enter a number")).toBeVisible();
  await expect(page.locator("[aria-live='polite']")).toContainText("Fix the highlighted fields");
});

test("no page scrolls sideways on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const r of ROUTES) {
    await page.goto(r.path);
    await ready(page);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(over, `${r.path} overflows by ${over}px`).toBeLessThanOrEqual(0);
  }
});

test("mobile navigation opens the menu sheet", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await ready(page);
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Portfolio" }).click();
  await expect(page).toHaveURL(/portfolio/);
});

test("screenshots of every page at desktop and phone widths, light and dark", async ({ page }) => {
  test.setTimeout(240_000);
  for (const scheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    for (const [w, h, tag] of [[1440, 900, "1440"], [390, 844, "390"]] as const) {
      await page.setViewportSize({ width: w, height: h });
      for (const r of ROUTES) {
        await page.goto(r.path);
        await ready(page);
        await page.screenshot({ path: path.join(SHOTS, `${r.name}-${tag}-${scheme}.png`), fullPage: true });
      }
    }
  }
});
