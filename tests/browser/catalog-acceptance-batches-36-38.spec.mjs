import { expect, test } from "@playwright/test";

test("the former Fort Walker name still leads to a single current profile", async ({ page }) => {
  await page.goto("/directory/?q=Fort%20Walker");
  const result = page.locator('.directory-row a[href^="/assets/fort-walker/"]').first();
  await expect(result).toBeVisible();
  await result.click();
  await expect(page.locator("main h1")).toHaveText("Fort Anderson-Pinn-Hill (Fort A.P. Hill)");
});

test("operator links and program contacts use their verified destinations", async ({ page }) => {
  for (const [slug, email] of [
    ["front-royal-warren-county", "jsnider@warrencountyva.gov"],
    ["hampton-roads-exec", "info@flypvg.com"],
    ["hampton-university", "aviation@hamptonu.edu"],
    ["james-madison-university", "ciseindustrypartners@jmu.edu"],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(`.contact-section a[href="mailto:${email}"]`)).toBeVisible();
  }
  await page.goto("/assets/lake-country-rgnl/");
  await expect(page.locator("main")).toContainText("Clarksville");
  await expect(page.locator("main")).not.toContainText("Clarkesville");
  await page.goto("/assets/lake-anna/");
  await expect(page.locator(".location-section")).toContainText("23024");
  await expect(page.getByRole("link", { name: "Visit website" })).toHaveCount(0);
});
