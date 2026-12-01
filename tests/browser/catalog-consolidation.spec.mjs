import { expect, test } from "@playwright/test";

test("older project links open the lab, university, or airport with the project context", async ({ page }) => {
  for (const [oldSlug, parentSlug, context] of [
    ["jmu-drone-challenge", "jmu-x-labs", "Past project:"],
    ["longwood-seed-autonomous-marine-project", "longwood-university", "Bathymetrix"],
    ["roanoke-smart-airspace-demonstration-vertiport", "roanokeblacksburg-rgnl-woodrum-fld", "Past demonstration:"],
    ["stafford-regional-airport-aam-integration-project-site", "washington-execstafford-rgnl", "Project participation:"],
  ]) {
    await page.goto(`/assets/${oldSlug}/`);
    await expect(page).toHaveURL(`/assets/${parentSlug}/`);
    await expect(page.locator(".overview-section")).toContainText(context);
    expect(await page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(page.viewportSize().width);
  }
});

test("a search by an old project name returns the retained lab record", async ({ page }) => {
  await page.goto("/map/?q=JMU%20Drone%20Challenge");
  await expect(page.locator(".result-row h3").filter({ hasText: "JMU X-Labs" })).toHaveCount(1);
  await expect(page.locator(".result-row h3").filter({ hasText: "JMU Drone Challenge" })).toHaveCount(0);
});
