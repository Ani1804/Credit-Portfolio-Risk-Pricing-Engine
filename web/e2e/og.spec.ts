import { test } from "@playwright/test";
import path from "node:path";

// Renders the Open Graph image from the real overview page. Run with: OG=1 npx playwright test og
test("render og image", async ({ page }) => {
  test.skip(!process.env.OG, "only when OG=1");
  await page.setViewportSize({ width: 1200, height: 630 });
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  await page.locator("[aria-busy='true']").waitFor({ state: "detached" });
  await page.addStyleTag({ content: "aside,header.sticky{display:none!important} .md\\:pl-60{padding-left:0!important} main{padding-top:40px!important}" });
  await page.screenshot({ path: path.join(__dirname, "..", "public", "og.png"), clip: { x: 0, y: 0, width: 1200, height: 630 } });
});
