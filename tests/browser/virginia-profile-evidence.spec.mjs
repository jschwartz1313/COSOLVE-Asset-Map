import { expect, test } from "@playwright/test";

test("program contacts and central referrals have distinct scopes", async ({ page }) => {
  await page.goto("/assets/arlington-joint-public-safety-uas-program/");
  await expect(page.locator('.contact-section a[href="mailto:UASProgram@arlingtonva.us"]')).toBeVisible();

  await page.goto("/assets/nasa-wallops-uas-test-and-integration-facility/");
  await expect(page.locator('.contact-section a[href="tel:757-824-1000"]')).toBeVisible();
  await expect(page.locator(".contact-scope")).toContainText("not a dedicated UAS facility line");
});

test("documented use, not a replacement award alone, supports active status", async ({ page }) => {
  await page.goto("/assets/occoquan-police-department-public-safety-drone-program/");
  const activity = page.locator(".activity-section");
  await expect(activity).toContainText("$24,257");
  await expect(activity).toContainText("not a completed purchase");
  await expect(activity).toContainText("Holiday Artisan Market");
  await expect(activity.locator(".section-kicker")).toHaveText("Active");

  await page.goto("/assets/radford-university-first-responder-uas-capability/");
  await expect(activity).toContainText("does not establish delivery");
  await expect(activity.locator(".section-kicker")).toHaveCount(0);

  await page.goto("/assets/virginia-space-grant-consortium-drone-academies/");
  await expect(activity.locator(".section-kicker")).toHaveText("Historical");
  await expect(activity).toContainText("2020-2023");
});

test("a program contact and an acquisition press contact explain their scope", async ({ page }) => {
  await page.goto("/assets/757-collab/");
  await expect(page.locator('.contact-section a[href="mailto:sabrina@757collab.org"]')).toBeVisible();
  await expect(page.locator(".contact-scope")).toContainText("Capital Access Program");
  await page.goto("/assets/rapidflight-uas-manufacturing-headquarters/");
  await expect(page.locator(".contact-scope")).toContainText("media questions");
  await expect(page.locator(".contact-scope")).toContainText("current business inquiries");
});

test("the map distinguishes a university property from a multi-site program", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const morven = "university-of-virginia-morven-sustainability-lab";
  const network = "virginia-aam-smart-airspace-program";
  const feature = slug => features.find(f => f.properties.slug === slug);
  expect(feature(morven).geometry.coordinates).toEqual([-78.466897, 37.961406]);
  expect(feature(network).geometry).toBeNull();
  expect(feature("sedaro").geometry.coordinates).toEqual([-77.111424, 38.881683]);
  expect(feature("lynchburg-fire-department-uav-team").geometry.coordinates).toEqual([-79.145988, 37.413664]);

  await page.goto(`/assets/${morven}/`);
  await expect(page.locator(".location-section")).toContainText("600 Morven Drive");
  await expect(page.locator(".location-section")).toContainText("Site or campus");
  await page.goto(`/assets/${network}/`);
  await expect(page.locator(".location-section")).toContainText("No single point");
});
