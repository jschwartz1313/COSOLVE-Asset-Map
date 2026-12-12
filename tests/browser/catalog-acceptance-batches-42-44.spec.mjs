import { expect, test } from "@playwright/test";

test("county airport profiles show the operator's physical address", async ({ page }) => {
  for (const [slug, address, email] of [
    ["orange-county", "11275 Aviation Way", "pweber@orangecountyva.gov"],
    ["richmond-execchesterfield-county", "7427 Airfield Drive", "wilkinsonj@chesterfield.gov"],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".location-section dd").first()).toContainText("Airport reference point");
    await expect(page.locator(".location-section dd").nth(1)).toHaveText(new RegExp(`^${address}`));
    await expect(page.locator(`.contact-section a[href="mailto:${email}"]`)).toBeVisible();
  }
});

test("a workforce course stays on the college profile with a registration contact", async ({ page }) => {
  await page.goto("/assets/piedmont-virginia-community-college-suas-public-safety-courses/");
  await expect(page).toHaveURL("/assets/piedmont-virginia-community-college/");
  await expect(page.locator(".overview-section")).toContainText("Remote Pilot Airman");
  await expect(page.locator('.contact-section a[href="mailto:workforce@pvcc.edu"]')).toBeVisible();
});

test("the aviation park has its own reference, distinct from the airport", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson?q=Shenandoah+Valley");
  const { features } = await response.json();
  const point = slug => features.find(row => row.properties.slug === slug)?.geometry?.coordinates;
  expect(point("shenandoah-valley-aviation-technology-park")).toEqual([-78.896945, 38.268446]);
  expect(point("shenandoah-valley-rgnl")).toEqual([-78.896447, 38.263841]);
  await page.goto("/assets/shenandoah-valley-aviation-technology-park/");
  await expect(page.locator(".site-readiness-section")).toContainText("Neither figure is vacant acreage");
});
