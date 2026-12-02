import { expect, test } from "@playwright/test";

test("VIPC portfolio filter identifies 39 records without changing ordinary categories", async ({ page }) => {
  await page.goto("/map/?portfolio=vipc");
  await expect(page.locator("#result-count")).toHaveText("39");
  await expect(page.getByLabel("VIPC portfolio listings", { exact: true })).toBeChecked();
  await expect(page.locator(".active-filter-chip")).toContainText("VIPC portfolio listings");
  await expect(page.locator(".result-row .affiliation-tag")).toHaveCount(39);
  const href = await page.locator("#directory-link").getAttribute("href");
  expect(href).toContain("portfolio=vipc");
  await page.locator("#directory-link").click();
  await expect(page.getByLabel("VIPC portfolio listings", { exact: true })).toBeChecked();
  await expect(page.locator(".directory-heading h2")).toHaveText("39 matching assets");
});

test("VIPC badges stay on one line in narrow map results", async ({ page }, info) => {
  await page.setViewportSize({ width: info.project.name.startsWith("mobile") ? 320 : 1280, height: 900 });
  await page.goto("/map/?portfolio=vipc");
  const workspace = page.locator("[data-map-app]");
  await expect(workspace).toHaveAttribute("aria-busy", "false");
  await workspace.evaluate(el => el.style.setProperty("--results-panel-width", "260px"));
  const badges = page.locator(".result-row .affiliation-tag");
  await expect(badges).toHaveCount(39);
  const wrappedOrClipped = await badges.evaluateAll(elements => elements.filter(badge => {
    const range = document.createRange();
    range.selectNodeContents(badge);
    const bounds = badge.getBoundingClientRect();
    const row = badge.closest(".result-meta").getBoundingClientRect();
    return range.getClientRects().length !== 1 || badge.scrollWidth > badge.clientWidth + 1
      || bounds.right > row.right + 1;
  }).map(badge => badge.textContent));
  expect(wrappedOrClipped).toEqual([]);
});

test("Jefferson Lab is attributed to SURA on the map, in the directory and on its profile", async ({ page }) => {
  const label = "VIPC portfolio via SURA";
  await page.goto("/map/?q=Jefferson%20Lab&portfolio=vipc");
  const row = page.locator(".result-row").filter({ hasText: "Jefferson Lab" });
  await expect(row.locator(".affiliation-tag")).toHaveText(label);
  await row.click();
  await expect(page.locator(".map-popup .affiliation-tag")).toHaveText(label);

  await page.goto("/directory/?q=Jefferson%20Lab&portfolio=vipc");
  const listing = page.locator(".directory-row").filter({ hasText: "Jefferson Lab" });
  await expect(listing.locator(".affiliation-tag")).toHaveText(label);
  await listing.locator("h3 a").click();
  const badge = page.locator(".detail-header .affiliation-tag");
  await expect(badge).toHaveText(label);
  await expect(badge).toHaveAttribute("title", /Southeastern Universities Research Association .* on behalf of Jefferson Lab/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize().width);
});

test("portfolio profiles preserve review separation and fit phone and desktop widths", async ({ page }) => {
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/assets/allocortech/");
    await expect(page.locator(".detail-header .affiliation-tag")).toHaveText("VIPC portfolio organization");
    await expect(page.locator(".location-section")).toContainText("440 N Commerce Ave");
    await expect(page.locator(".location-section")).toContainText("Site or campus");
    await expect(page.getByRole("link", { name: "Visit website", exact: true }))
      .toHaveAttribute("href", "https://www.allocor.tech/");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await expect(page.locator(".detail-header")).not.toContainText("Editorially reviewed");
  }
  await page.goto("/assets/leaf/");
  await expect(page.getByRole("link", { name: "Visit website", exact: true })).toHaveCount(0);
  await expect(page.locator(".overview-section")).toContainText("does not identify an official company website");
});
