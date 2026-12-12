import { expect, test } from "@playwright/test";

test("the statewide CCI network maps its Arlington office, not a flight site", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const point = slug => features.find(f => f.properties.slug === slug)?.geometry;
  expect(point("commonwealth-cyber-initiative")?.coordinates).toEqual([-77.115617, 38.880843]);
  expect(point("eksdyne")).toBeNull();
  await page.goto("/assets/commonwealth-cyber-initiative/");
  await expect(page.locator(".location-section")).toContainText("900 N. Glebe Road");
  await expect(page.locator("main")).toContainText("Arlington");
  await page.goto("/assets/craney-island-marine-terminal-project/");
  await expect(page.locator("main")).toContainText("Proposed marine terminal");
});

test("flight school and campus inquiries use the published addresses", async ({ page }) => {
  await page.goto("/assets/eagles-nest/");
  await expect(page.locator(".contact-section a[href='mailto:flightservices@eaglesnest.aero']")).toHaveCount(1);
  await page.goto("/assets/eastern-mennonite-university/");
  await expect(page.locator(".contact-section a[href='mailto:drones@emu.edu']")).toHaveCount(1);
  await page.goto("/assets/emory-henry-university/");
  await expect(page.locator("main")).toContainText("ENVS 330");
});
