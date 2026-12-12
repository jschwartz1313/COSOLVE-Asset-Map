import { expect, test } from "@playwright/test";

test("office moves and conflicting locations reach the map", async ({ request }) => {
  const response = await request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const points = new Map(features.map(f => [f.properties.slug, f.geometry?.coordinates ?? null]));
  expect(points.get("d-fend-solutions-north-american-headquarters")).toEqual([-77.230389, 38.922094]);
  expect(points.get("frederick-county-sheriffs-office-suas-program")).toEqual([-78.149233, 39.150659]);
  expect(points.get("gotak")).toBeNull();
});

test("college programs retain existing links and distinguish training from planned expansion", async ({ page }) => {
  await page.goto("/assets/danville-community-college-unmanned-systems-courses/");
  await expect(page.locator("h1")).toContainText("Small Unmanned Aircraft Systems Certificate");
  await expect(page.locator('a[href="mailto:advising@danville.edu"]')).toBeVisible();
  await page.goto("/assets/eastern-shore-community-college-unmanned-systems-courses/");
  await expect(page.locator('a[href="mailto:workforce@es.vccs.edu"]')).toBeVisible();
  await expect(page.locator("main")).toContainText("proposed living laboratory");
  await expect(page.getByRole("link", { name: "Visit website" }))
    .toHaveAttribute("href", "https://es.vccs.edu/escc-awarded-grant-to-fund-uas-program/");
});

test("utility and aviation profiles link to their operators rather than the industry directory", async ({ page }) => {
  for (const [slug, url] of [
    ["dominion-energy-uas-program", "https://www.dominionenergy.com/virginia/customer-support"],
    ["dynamic-aviation", "https://www.dynamicaviation.com/contact-us/"],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator('main a[href="https://www.vedp.org/industry/unmanned-systems"]')).toHaveCount(0);
    await expect(page.locator(`main [aria-labelledby="contact-location-heading"] a[href="${url}"]`).first()).toBeVisible();
  }
});

test("county and police inquiries have different contacts", async ({ page }) => {
  await page.goto("/assets/fairfax-county-unmanned-aircraft-systems-program/");
  await expect(page.locator('a[href="mailto:UAS@fairfaxcounty.gov"]')).toBeVisible();
  await page.goto("/assets/fairfax-county-police-drone-as-first-responder-program/");
  await expect(page.locator('a[href="mailto:FCPDChiefsOffice@fairfaxcounty.gov"]')).toBeVisible();
});

test("Gloucester's grant is not represented as a confirmed operating team", async ({ page }) => {
  await page.goto("/assets/gloucester-county-sheriffs-office-uas-program/");
  await expect(page.locator("main")).toContainText("Equipment delivery and current operations are unconfirmed");
  await expect(page.getByRole("link", { name: "Visit website" }))
    .toHaveAttribute("href", "https://gloucesterva.gov/sheriff");
});
