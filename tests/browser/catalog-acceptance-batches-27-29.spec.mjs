import { expect, test } from "@playwright/test";

test("town awards stay in the inventory without a facility pin", async ({ page }) => {
  const response = await page.request.get("/api/assets.geojson");
  expect(response.ok()).toBeTruthy();
  const { features } = await response.json();
  for (const town of ["rocky-mount", "scottsville"]) {
    const slug = `town-of-${town}-first-responder-uas-capability`;
    expect(features.find(f => f.properties.slug === slug)?.geometry).toBeNull();
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".contact-section")).not.toContainText("DCJS");
    await expect(page.locator(".focus-section")).not.toContainText("Search and rescue");
    await expect(page.locator("main")).toContainText("does not confirm delivery");
  }
});

test("VCU research team, laboratory and degree have separate destinations", async ({ page }) => {
  for (const [slug, url] of [
    ["vcu-robotics-and-autonomous-systems-group", "https://egr.vcu.edu/ras-research/"],
    ["vcu-autonomous-robots-and-vehicles-laboratory", "https://arvl.lab.vcu.edu/"],
    ["vcu-robotics-and-autonomous-systems-engineering-bs", "https://bulletin.vcu.edu/undergraduate/engineering/robotics-auto-systems-eng-bs/"],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".contact-section").getByRole("link", { name: "Visit website" }))
      .toHaveAttribute("href", url);
    await expect(page.locator(".location-section")).toContainText("601 West Main Street");
  }
});

test("the statewide exchange and vehicle track link directly to their respective programs", async ({ page }) => {
  await page.goto("/assets/virginia-flight-information-exchange/");
  await expect(page.locator(".contact-section a").first()).toHaveAttribute("href", /#flight-exchange$/);
  await page.goto("/assets/virginia-international-raceway-automated-vehicle-test-environment/");
  await expect(page.locator(".contact-section a").first()).toHaveAttribute("href", "https://www.vtti.vt.edu/facilities/vir.html");
  await page.goto("/assets/virginia-space-grant-consortium-drone-academies/");
  await expect(page.locator("main h1")).toHaveText("Virginia Space Grant Consortium GeoTEd-UAS");
});
