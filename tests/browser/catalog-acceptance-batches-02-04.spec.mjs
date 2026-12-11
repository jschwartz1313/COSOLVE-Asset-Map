import { expect, test } from "@playwright/test";

test("Cardinal Center is a program with a verified institutional route and no facility pin", async ({ page }) => {
  const slug = "energy-centric-uas-center-for-critical-infrastructure";
  await page.goto(`/assets/${slug}/`);
  await expect(page.getByRole("heading", { name: "Cardinal Center for Autonomy and Energy" })).toBeVisible();
  await expect(page.locator(".location-section")).toContainText("Service area / multiple sites");
  await expect(page.getByRole("link", { name: "Visit website", exact: true }))
    .toHaveAttribute("href", "https://www.rbc.edu/news-releases/rbc-will-serve-as-operations-site-for-uas-center/");
  const response = await page.request.get("/api/assets.geojson?q=Cardinal+Center");
  expect(response.ok()).toBeTruthy();
  const feature = (await response.json()).features.find(item => item.properties.slug === slug);
  expect(feature?.properties.record_type).toBe("program");
  expect(feature.geometry).toBeNull();
});

test("the former Liquid Robotics site remains searchable as historical context", async ({ page }) => {
  await page.goto("/directory/?q=Liquid+Robotics");
  await page.getByRole("link", {name: "Former Liquid Robotics Herndon Site", exact: true}).click();
  await expect(page.getByRole("heading", {name: "Former Liquid Robotics Herndon Site", exact: true})).toBeVisible();
  await expect(page.locator(".activity-section")).toContainText("Historical");
});
