import { expect, test } from "@playwright/test";

test("the user guide opens from the top-right About link", async ({ page }, info) => {
  const about = page.locator(".site-header").getByRole("link", { name: "About", exact: true });
  const header = page.locator(".site-header");
  for (const width of [320, 650, 651, 820, 1100, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    await page.goto("/map/");
    await expect(about).toBeInViewport({ ratio: 1 });
    const linkBox = await about.boundingBox();
    const headerBox = await header.boundingBox();
    expect(headerBox.x + headerBox.width - linkBox.x - linkBox.width).toBeLessThanOrEqual(28);
    expect(linkBox.y + linkBox.height).toBeLessThanOrEqual(headerBox.y + headerBox.height);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }

  await page.setViewportSize({ width: info.project.name.startsWith("mobile") ? 320 : 1440, height: 850 });
  await about.focus();
  await about.press("Enter");
  await expect(page).toHaveURL(/\/about\/$/);
  await expect(about).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("heading", { name: "About the Asset Map", level: 1 })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize().width);
  await page.screenshot({ path: info.outputPath("about-guide.png"), animations: "disabled", scale: "css" });

  const contents = page.getByRole("navigation", { name: "On this page" });
  await expect(contents.getByRole("link")).toHaveCount(6);
  await contents.getByRole("link", { name: "Compare assets" }).click();
  await expect(page).toHaveURL(/#compare-assets$/);
  await expect(page.getByRole("heading", { name: "Compare assets", exact: true })).toBeInViewport();
  await page.getByRole("main").getByRole("link", { name: "About the data", exact: true }).click();
  await expect(page).toHaveURL(/\/about-data\/$/);
});
