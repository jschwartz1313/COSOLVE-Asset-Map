import { expect, test } from "@playwright/test";

test("Test sites, Industry, and Compare stay in the primary navigation without duplicates in More", async ({ page }, info) => {
  const nav = page.getByRole("navigation", { name: "Primary navigation" });
  for (const width of [320, 390, 391, 651, 761, 820, 1100, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    await page.goto("/map/");
    const testSites = nav.getByRole("link", { name: "Test sites", exact: true });
    const industry = nav.getByRole("link", { name: "Industry", exact: true });
    const compare = nav.getByRole("link", { name: "Compare", exact: true });
    await expect(testSites).toBeInViewport({ ratio: 1 });
    await expect(industry).toBeInViewport({ ratio: 1 });
    await expect(compare).toBeInViewport({ ratio: 1 });
    await expect(nav.locator(".header-menu-panel a[href$='/test-sites/'], .header-menu-panel a[href$='/manufacturing/'], .header-menu-panel a[href$='/compare/']")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    expect(await nav.locator(":scope > a, :scope > details > summary").evaluateAll(items =>
      items.filter(item => item.scrollWidth > item.clientWidth + 1).map(item => item.textContent.trim()),
    )).toEqual([]);
    if (width === 320) {
      await page.locator(".site-header").screenshot({ path: info.outputPath("mobile-industry-nav.png"), scale: "css" });
    }
  }
  await page.setViewportSize({ width: 320, height: 850 });
  await nav.getByRole("link", { name: "Test sites", exact: true }).click();
  await expect(page).toHaveURL(/\/test-sites\/$/);
  await expect(nav.getByRole("link", { name: "Test sites", exact: true })).toHaveAttribute("aria-current", "page");
  await nav.getByRole("link", { name: "Industry", exact: true }).click();
  await expect(page).toHaveURL(/\/manufacturing\/$/);
  await expect(nav.getByRole("link", { name: "Industry", exact: true })).toHaveAttribute("aria-current", "page");
  await nav.getByRole("link", { name: "Compare", exact: true }).click();
  await expect(page).toHaveURL(/\/compare\/$/);
});

test("desktop pages keep the rail directly below the header in both scroll directions", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 });
  for (const path of ["/regions/compare/", "/directory/", "/test-sites/", "/manufacturing/", "/compare/", "/about/"]) {
    await page.goto(path);
    for (const offset of [450, 25, 0]) {
      const bounds = await page.evaluate(y => {
        window.scrollTo(0, y);
        const header = document.querySelector(".site-header").getBoundingClientRect();
        const rail = document.querySelector(".primary-nav").getBoundingClientRect();
        return { top: header.top, gap: rail.top - header.bottom, bottom: rail.bottom - innerHeight };
      }, offset);
      expect(bounds, path + " at " + offset).toEqual({ top: 0, gap: 0, bottom: 0 });
    }
  }
});

test("short desktop pages contain rail scrolling and More below the header", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 300 });
  await page.goto("/regions/compare/");
  await page.evaluate(() => window.scrollTo(0, 200));
  const rail = page.locator(".primary-nav");
  const header = await page.locator(".site-header").boundingBox();
  await rail.locator(".navigation-menu > summary").click();
  const panel = await rail.locator(".header-menu-panel").boundingBox();
  expect(panel.y).toBeGreaterThanOrEqual(header.height);
  expect(panel.y + panel.height).toBeLessThanOrEqual(300);
  await page.keyboard.press("Escape");
  await rail.hover();
  await page.mouse.wheel(0, -900);
  await expect.poll(() => rail.evaluate(el => el.scrollTop)).toBe(0);
  expect((await rail.boundingBox()).y).toBe(header.height);
  expect((await page.locator(".site-header").boundingBox()).y).toBe(0);
  expect(await page.evaluate(() => scrollY)).toBe(200);
});

for (const height of [900, 621, 540, 400]) {
  test(`desktop map rail aligns and More is reachable at ${height}px high`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height });
    await page.goto("/map/");
    const active = page.locator('.primary-nav > a[aria-current="page"]');
    const workspace = page.locator(".map-workspace");
    const header = page.locator(".site-header");
    const rail = page.locator(".primary-nav");
    const bounds = await header.boundingBox();
    expect((await rail.boundingBox()).y).toBe(bounds.y + bounds.height);
    expect(await header.evaluate(el => getComputedStyle(el).position)).toBe("fixed");
    await expect(page.locator("html")).toHaveCSS("overscroll-behavior-y", "none");
    await expect(page.locator(".filter-fields-scroll")).toHaveCSS("overscroll-behavior-y", "contain");
    expect(Math.abs((await active.boundingBox()).y - (await workspace.boundingBox()).y)).toBeLessThanOrEqual(1);
    const more = page.locator(".navigation-menu > summary");
    if (height > 460) await expect(more).toBeInViewport({ ratio: 1 });
    await more.click();
    expect((await rail.locator(".header-menu-panel").boundingBox()).y).toBeGreaterThanOrEqual(bounds.height);
    const about = page.locator('.header-menu-panel a[href$="/about-data/"]');
    await expect(about).toBeInViewport({ ratio: 1 });
    await about.click();
    await expect(page).toHaveURL(/\/about-data\/$/);
  });
}
