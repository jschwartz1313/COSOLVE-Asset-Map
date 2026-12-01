import { expect, test } from "@playwright/test";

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
