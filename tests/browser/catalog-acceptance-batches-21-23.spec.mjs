import { expect, test } from "@playwright/test";

test("courses, policies and related services resolve to a single searchable parent", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const points = new Map(features.map(f => [f.properties.slug, f.geometry]));
  expect(points.get("pittsylvania-county-first-responder-uas-capability")).toBeNull();
  expect(points.get("prince-william-county-police-suas-team").coordinates).toEqual([-77.359324, 38.685819]);
  for (const [slug, parent, detail] of [
    ["mountain-gateway-community-college-unmanned-systems-courses", "mountain-gateway-community-college", "two-day remote pilot exam preparation course for first responders"],
    ["nasa-langley-autonomy-incubator", "nasa-langley-research-center", "Autonomy Incubator"],
    ["newport-news-drones-as-first-responders-program", "newport-news-police-and-fire-drone-unit", "Drones as First Responders"],
    ["norfolk-harbor-patrol-drone-capability", "norfolk-police-uas-team", "Harbor Patrol uses aerial drones"],
    ["old-dominion-university-uas-operations-program", "old-dominion-university", "Policy 3015"],
    ["piedmont-virginia-community-college-suas-public-safety-courses", "piedmont-virginia-community-college", "Remote Pilot Airman"],
  ]) {
    expect(points.has(slug), slug).toBe(false);
    expect(points.has(parent), parent).toBe(true);
    await page.goto(`/assets/${slug}/`);
    expect(new URL(page.url()).pathname).toBe(`/assets/${parent}/`);
    await expect(page.locator(".overview-section")).toContainText(detail);
  }
  await page.goto("/directory/?q=Norfolk%20Harbor%20Patrol%20Drone%20Capability");
  await expect(page.locator(".directory-row").filter({ hasText: "Norfolk Police Drone Operations" })).toHaveCount(1);
});

test("retained credentials and programs use direct inquiry routes", async ({ page }) => {
  await page.goto("/assets/mountain-empire-community-college-uas-program/");
  await expect(page.locator("h1")).toContainText("Smart Farming I Certificate");
  await expect(page.locator(".contact-section")).toContainText("276-523-2400");
  await page.goto("/assets/odu-national-security-institute/");
  await expect(page.locator('.contact-section a[href="https://www.odu.edu/national-security/engage"]')).toBeVisible();
  await page.goto("/assets/moog-blacksburg-power-and-data-division/");
  await expect(page.locator('a[href="mailto:poweranddata@moog.com"]')).toBeVisible();
  await page.goto("/assets/prince-william-county-police-suas-team/");
  await expect(page.locator(".contact-section")).toContainText("703-792-5123");
  await expect(page.locator("main")).not.toContainText("8900 Freedom Center");
});

test("legacy recruiting and report routes are not used as business contacts", async ({ page }) => {
  await page.goto("/assets/autonomous-flight-technologies/");
  const contact = page.locator(".contact-section");
  await expect(page.locator(".location-section dd")).toContainText(["164 East Main Street"]);
  await expect(contact).toContainText("540-647-0484");
  await expect(contact.locator('a[href*="recruit"]')).toHaveCount(0);
  await expect(contact.locator('a[href$="/careers"]')).toHaveCount(0);
  await page.goto("/assets/ata-aviation/");
  await expect(contact.locator('a[href="https://ata-llc.com/contact/"]')).toBeVisible();
  await page.goto("/assets/campbell-county-sheriffs-office-drone-program/");
  await expect(contact.locator('a[href*="/Annual-Reports"]')).toHaveCount(0);
});
