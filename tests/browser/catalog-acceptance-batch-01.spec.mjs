import { expect, test } from "@playwright/test";

test("Volvo links to the commercial team and describes current assembly", async ({ page }) => {
  await page.goto("/assets/volvo-trucks-new-river-valley-plant/");
  await expect(page.locator(".overview-section")).toContainText("is assembled there");
  await expect(page.locator(".activity-section")).toContainText("Active");
  await expect(page.locator(".contact-section").getByRole("link", {name: "Open contact information"}))
    .toHaveAttribute("href", "https://www.volvoautonomoussolutions.com/en-en/contact-us.html");
});

test("New River certificate remains discoverable without a single campus marker", async ({ page }) => {
  const slug = "new-river-community-college-suas-remote-pilot-ground-school";
  await page.goto(`/assets/${slug}/`);
  await expect(page.getByRole("heading", { name: "New River Community College Unmanned Systems Certificate" }))
    .toBeVisible();
  await expect(page.locator(".location-section")).toContainText("No single campus pin");
  await expect(page.locator(".contact-section").getByRole("link", { name: "jlevy@nr.edu" }))
    .toHaveAttribute("href", "mailto:jlevy@nr.edu");
  await page.goto("/directory/?q=New+River+Community+College");
  await expect(page.locator(`a[href="/assets/${slug}/"]`).first()).toBeVisible();
  const response = await page.request.get("/api/assets.geojson?q=New+River+Community+College");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const record = features.find(feature => feature.properties.slug === slug);
  expect(record).toBeDefined();
  expect(record.geometry).toBeNull();
});
