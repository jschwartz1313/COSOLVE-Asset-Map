import { expect, test } from "@playwright/test";

for (const path of ["/test-sites/", "/manufacturing/"]) {
  test(path + " keeps reference results when only an outcome is selected", async ({page}) => {
    await page.goto(path);
    const heading = page.locator(".test-results-heading h2");
    const unfiltered = await heading.innerText();
    expect(parseInt(unfiltered)).toBeGreaterThan(0);
    await page.goto(path + "?outcome=match");
    await expect(heading).toHaveText(unfiltered);
    await expect(page.getByRole("status").filter({hasText:"No outcome filter"})).toBeVisible();
    await expect(page.locator(".test-site-result").first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(page.viewportSize().width);
  });
}

test("Virginia manufacturing results distinguish production from outside access", async ({page}) => {
  await page.goto("/manufacturing/?process=semiconductor-fabrication&outcome=match");
  const row = page.locator(".test-site-result").filter({hasText:"Micron Manassas"});
  await expect(row).toContainText("Own-product manufacturing");
  await expect(row.getByRole("link", {name:"Capability source"}))
    .toHaveAttribute("href", "https://www.micron.com/us-expansion/virginia");
  await page.goto("/manufacturing/?process=semiconductor-fabrication&access=commercial&outcome=match");
  await expect(page.locator(".test-site-result").filter({hasText:"Micron Manassas"})).toHaveCount(0);
});
