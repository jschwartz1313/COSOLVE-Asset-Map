import { expect, test } from "@playwright/test";

test("delivery history and a documented business office have different map treatment", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const wing = "wing-christiansburg-drone-delivery-program";
  expect(features.find(f => f.properties.slug === wing)?.geometry).toBeNull();
  expect(features.find(f => f.properties.slug === "757-collab")?.geometry?.coordinates)
    .toEqual([-76.289428, 36.851295]);
  await page.goto(`/assets/${wing}/`);
  await expect(page.locator("main")).toContainText("2019");
  await expect(page.locator(".contact-section a").first()).toHaveAttribute("href", "https://wing.com/news/wing-and-doordash-expand-drone-delivery");
  await page.goto("/assets/757-collab/");
  await expect(page.locator(".location-section")).toContainText("400 Granby Street");
});

test("airport and college contacts reach the relevant operators", async ({ page }) => {
  await page.goto("/assets/blue-ridge/");
  await expect(page.locator(".location-section")).toContainText("525 Airport Road");
  await expect(page.locator(".contact-section a[href='https://www.flyblueridge.com/pilot-services']")).toHaveCount(1);
  await page.goto("/assets/blue-ridge-community-college/");
  await expect(page.locator(".contact-section a[href='mailto:fitzgeraldm@brcc.edu']")).toHaveCount(1);
  await page.goto("/assets/brightpoint-community-college/");
  await expect(page.locator("main")).toContainText("UMS 107");
});
