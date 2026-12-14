import { expect, test } from "@playwright/test";

test("airport profiles use the public office rather than unrelated departments", async ({ page }) => {
  await page.goto("/assets/luray-caverns/");
  await expect(page.locator(".location-section")).toContainText("1504 Airport Road");
  await expect(page.locator('.contact-section a[href="mailto:FBO@lurayairport.com"]')).toBeVisible();
  await page.goto("/assets/new-kent-county/");
  await expect(page.getByRole("link", { name: "Visit website" }))
    .toHaveAttribute("href", "https://www.newkent-va.us/Directory.aspx?did=28");
  await page.goto("/assets/newport-newswilliamsburg-intl/");
  await expect(page.locator(".contact-section")).toContainText("757-877-0221");
});

test("Drone FMS search shows the contract office without claiming a development facility", async ({ page }) => {
  await page.goto("/directory/?q=Drone+FMS");
  await expect(page.locator('.directory-row a[href^="/assets/mobius-logic/"]').first()).toBeVisible();
  const response = await page.request.get("/api/assets.geojson?q=Drone+FMS");
  const { features } = await response.json();
  expect(features.find(row => row.properties.slug === "mobius-logic")?.geometry.coordinates)
    .toEqual([-77.221456, 38.923514]);
  await page.goto("/assets/mobius-logic/");
  await expect(page.locator(".location-section")).toContainText("1775 Tysons Boulevard");
  await expect(page.locator(".location-section")).toContainText("not a confirmed development facility");
  await expect(page.locator('.contact-section a[href="https://www.mobiuslogic.com/technologies/drone-fms"]')).toBeVisible();
});

test("the college distinguishes historical drone classes from certificate enrollment", async ({ page }) => {
  await page.goto("/assets/mountain-gateway-community-college/");
  await expect(page.locator(".activity-section")).toContainText("221-810-06");
  await expect(page.locator(".activity-section")).toContainText("2021-22");
  await expect(page.locator(".overview-section")).toContainText("not an open registration notice");
});
