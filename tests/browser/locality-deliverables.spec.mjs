import { expect, test } from "@playwright/test";

test("locality filter and overlay work independently and follow a copied map URL", async ({ page }) => {
  await page.goto("/map/");
  await expect(page.locator(".result-row").first()).toBeVisible();
  const openFilters = page.locator(".filter-open");
  if (await openFilters.isVisible()) await openFilters.click();
  const locality = page.locator("#asset-filters select[name=locality]");
  await locality.selectOption("Suffolk");
  const filtered = page.waitForResponse((response) =>
    response.url().includes("/api/assets.geojson?") &&
    new URL(response.url()).searchParams.get("locality") === "Suffolk"
  );
  await page.locator("#asset-filters").getByRole("button", { name: "Apply filters" }).click();
  const data = await (await filtered).json();
  expect(data.result_count).toBeGreaterThan(0);
  expect(data.features.every((feature) => feature.properties.location.city === "Suffolk")).toBe(true);
  await expect(page.locator("#result-count")).toHaveText(String(data.result_count));
  await expect(page.getByRole("button", { name: "Remove Locality: Suffolk filter" })).toBeVisible();
  await page.locator(".map-layers summary").click();
  const overlay = page.waitForResponse((response) => response.url().includes("virginia-localities.geojson"));
  await page.locator("#locality-layer-toggle").check();
  expect((await overlay).ok()).toBe(true);
  const outline = page.locator('.leaflet-locality-boundaries-pane path:not([d="M0 0"])').first();
  await expect(outline).toBeVisible();
  await expect(page.locator('[data-legend-toggle="locality-layer-toggle"]')).toBeVisible();
  await expect(page.locator("#result-count")).toHaveText(String(data.result_count));
  await page.locator(".map-layers summary").click();
  await page.screenshot({ path: test.info().outputPath("locality-overlay.png") });

  await page.goto("/map/?locality=suffolk&map_layers=assets,state,localities&map_layers_v=5");
  await expect(outline).toBeVisible();
  await expect(locality).toHaveValue("Suffolk");
  await page.goto("/directory/?locality=Suffolk");
  await expect(page.locator("#directory-filters select[name=locality]")).toHaveValue("Suffolk");
  await expect(page.locator(".directory-row").first()).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    page.viewportSize().width,
  );
});

test("Virginia AIMS landing preview links to the working asset map", async ({ page }) => {
  await page.goto("/virginia-aims/");
  await expect(page.getByRole("heading", { level: 1, name: "Virginia AIMS" })).toBeVisible();
  await page.screenshot({ path: test.info().outputPath("aims-landing.png") });
  await page.getByRole("link", { name: "Open the asset map", exact: true }).click();
  await expect(page.locator("[data-map-app]")).toBeVisible();
});
