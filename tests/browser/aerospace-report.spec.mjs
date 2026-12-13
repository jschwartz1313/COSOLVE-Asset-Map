import { expect, test } from "@playwright/test";

test("a documented aircraft manufacturing profile is searchable and fits the standard design", async ({ page }, testInfo) => {
  test.setTimeout(120_000);
  await page.goto("/directory/?q=Heven+AeroTech+Winchester");
  await expect(page.locator(".directory-row"))
    .toContainText(["Heven AeroTech Winchester Innovation and Manufacturing Campus"]);
  const slug = "/assets/heven-aerotech-winchester-innovation-and-manufacturing-campus/";
  await page.goto(slug);
  await expect(page.locator(".activity-section"))
    .toContainText("not evidence of a public test service");
  await expect(page.locator(".test-specifications")).toHaveCount(0);
  await expect(page.locator(".overview-section"))
    .toContainText("location remains locality-level");
  await expect(page.locator('.detail-sidebar a[href="https://hevenaerotech.com/company/"]'))
    .toBeVisible();
  const overflow = await page
    .locator("h1, .detail-main p, .test-spec-list dd, .detail-sidebar dd")
    .evaluateAll(elements => elements
      .filter(el => el.scrollWidth > el.clientWidth + 1)
      .map(el => el.textContent));
  expect(overflow).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(page.viewportSize().width);
  await page.screenshot({
    path: testInfo.outputPath("manufacturer-light.png"),
    fullPage: true, animations: "disabled",
  });
});
