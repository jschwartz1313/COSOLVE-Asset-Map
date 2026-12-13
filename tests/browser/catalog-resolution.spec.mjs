import { expect, test } from "@playwright/test";

test("the Melfa airport uses the county's own website, evidence and contact route", async ({ page }) => {
  await page.goto("/assets/accomack-county/");
  const url = "https://www.accomack.gov/279/Airport";
  await expect(page.getByRole("link", { name: "Visit website", exact: true })).toHaveAttribute("href", url);
  await expect(page.getByRole("link", { name: "Open contact information" })).toHaveCount(0);
  await expect(page.locator('.contact-section a[href="tel:757-787-4600"]')).toBeVisible();
  await expect(page.locator('.contact-section a[href="mailto:bherbert@accomack.gov"]')).toBeVisible();
  await expect(page.locator(".location-section")).toContainText("FAA airport reference point");
  await expect(page.locator(".activity-section")).toContainText("MFV");
  await expect(page.locator("main")).not.toContainText("Unmanned aircraft systems");
  await expect(page.locator('main a[href="' + url + '"]')).toHaveCount(2);
});

test("archived leads do not appear in profile, directory or map results", async ({ request, page }) => {
  for (const [query, slug] of [
    ["VAPF", "l3harris-orange-county-propulsion-manufacturing-site"],
    ["Dam Neck", "nswcdd-dam-neck-activity"],
    ["UVision USA", "uvision-usa-stafford-production-and-training-center"],
    ["Blue Ridge Defense Works", "blue-ridge-defense-works"],
    ["Bath County", "bath-county-first-responder-uas-capability"],
    ["Buchanan County", "buchanan-county-first-responder-uas-capability"],
  ]) {
    expect((await request.get(`/assets/${slug}/`)).status()).toBe(404);
    const q = encodeURIComponent(query);
    await page.goto("/directory/?q=" + q);
    await expect(page.locator(`a[href^="/assets/${slug}/"]`)).toHaveCount(0);
    const { features } = await (await request.get("/api/assets.geojson?q=" + q)).json();
    expect(features.some(({ properties }) => properties.slug === slug)).toBe(false);
  }
});

test("contact-only locations and historical programs are clearly scoped", async ({ page }) => {
  await page.goto("/assets/virginia-tech-center-for-marine-autonomy-and-robotics/");
  await expect(page.locator(".location-section")).toContainText("3015 Torgersen Hall");
  await page.goto("/assets/ashland-police-department-drone-program/");
  await expect(page.locator(".activity-section")).toContainText("Historical");
  await expect(page.locator("main")).toContainText("a past example");
  await page.goto("/assets/mitre-national-range/");
  await expect(page.locator(".contact-section")).toContainText("Craig Ulsh");
  await expect(page.getByRole("link", { name: "Open contact information" })).toHaveAttribute("href", "https://www.mitre.org/resources/edge-lab");
  await page.goto("/assets/vims-autonomous-systems-laboratory/");
  await expect(page.locator("main h1")).toContainText("historical research");
  await page.goto("/assets/vidarr-virginia-beach-manufacturing-facility/");
  await expect(page.locator(".contact-section a[href^='mailto:']")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Open contact information" })).toHaveAttribute("href", "https://vidarrinc.com/contact/");
});
