import { expect, test } from "@playwright/test";

test("retired offices and merged projects are not counted as separate results", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  const points = new Map(features.map(f => [f.properties.slug, f.geometry]));
  expect(points.get("i-fly-drones-richmond-services-and-training")).toBeNull();
  expect(points.get("hampton-joint-police-and-fire-uas-unit").coordinates).toEqual([-76.344286, 37.028465]);
  expect(points.has("former-dedrone-washington-area-headquarters")).toBe(false);
  for (const [slug, parent, detail] of [
    ["george-mason-sparx", "george-mason-university", "SPARX"],
    ["fredericksburg-drone-as-first-responder-program", "fredericksburg-police-uas-team", "540-654-5916"],
  ]) {
    expect(points.has(slug)).toBe(false);
    await page.goto(`/assets/${slug}/`);
    expect(new URL(page.url()).pathname).toBe(`/assets/${parent}/`);
    await expect(page.locator(".overview-section")).toContainText(detail);
  }
});

test("university credentials and volunteering have distinct direct contacts", async ({ page }) => {
  await page.goto("/assets/laurel-ridge-community-college-unmanned-systems-courses/");
  await expect(page.locator("h1")).toContainText("Flight Operator Certificate");
  await expect(page.getByRole("link", { name: "Visit website" }))
    .toHaveAttribute("href", "https://laurelridge.edu/degree/small-unmanned-aircraft-systems-flight-operator-drones/");
  await page.goto("/assets/liberty-university-aeronautics-unmanned-aerial-systems-bs/");
  await expect(page.locator("h1")).toContainText("B.S. in Unmanned Aircraft Operations");
  await expect(page.locator('a[href="mailto:aeronautics@liberty.edu"]')).toBeVisible();
  await page.goto("/assets/liberty-university-uas-operational-experience/");
  await expect(page.locator('a[href="mailto:uasoperations@liberty.edu"]')).toBeVisible();
});

test("legacy company search and official department contacts survive corrections", async ({ page }) => {
  await page.goto("/directory/?q=Logos%20Technologies");
  const row = page.locator(".directory-row").filter({ hasText: "Twenty-Six Defense Maritime" });
  await expect(row).toHaveCount(1);
  await page.goto("/assets/logos-technologies/");
  await expect(page.locator(".contact-section")).toContainText("800-824-0682");
  await page.goto("/assets/james-city-county-police-drone-as-first-responder-program/");
  await expect(page.locator(".contact-section")).toContainText("757-253-1800");
  await expect(page.locator('main a[href*="/767/Police"]')).toHaveCount(0);
  await page.goto("/assets/madison-county-sheriffs-office-uas-program/");
  await expect(page.locator(".detail-header")).not.toContainText("Active");
});
