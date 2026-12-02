import { expect, test } from "@playwright/test";

test("Test sites and Compare stay in the primary navigation without duplicates in More", async ({ page }) => {
  const nav = page.getByRole("navigation", { name: "Primary navigation" });
  for (const width of [320, 390, 651, 820, 1100, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    await page.goto("/map/");
    const testSites = nav.getByRole("link", { name: "Test sites", exact: true });
    const compare = nav.getByRole("link", { name: "Compare", exact: true });
    await expect(testSites).toBeInViewport({ ratio: 1 });
    await expect(compare).toBeInViewport({ ratio: 1 });
    await expect(nav.locator(".header-menu-panel a[href$='/test-sites/'], .header-menu-panel a[href$='/compare/']")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.setViewportSize({ width: 320, height: 850 });
  await nav.getByRole("link", { name: "Test sites", exact: true }).click();
  await expect(page).toHaveURL(/\/test-sites\/$/);
  await expect(nav.getByRole("link", { name: "Test sites", exact: true })).toHaveAttribute("aria-current", "page");
  await nav.getByRole("link", { name: "Compare", exact: true }).click();
  await expect(page).toHaveURL(/\/compare\/$/);
});

for (const height of [900, 621, 540, 400]) {
  test(`desktop map rail aligns and More is reachable at ${height}px high`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height });
    await page.goto("/map/");
    const active = page.locator('.primary-nav > a[aria-current="page"]');
    const workspace = page.locator(".map-workspace");
    expect(Math.abs((await active.boundingBox()).y - (await workspace.boundingBox()).y)).toBeLessThanOrEqual(1);
    const more = page.locator(".navigation-menu > summary");
    if (height > 460) await expect(more).toBeInViewport({ ratio: 1 });
    await more.click();
    const about = page.locator('.header-menu-panel a[href$="/about-data/"]');
    await expect(about).toBeInViewport({ ratio: 1 });
    await about.click();
    await expect(page).toHaveURL(/\/about-data\/$/);
  });
}
