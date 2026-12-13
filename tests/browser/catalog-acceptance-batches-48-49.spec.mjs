import { expect, test } from "@playwright/test";

test("college training profiles link to the right contact and campus", async ({ page }) => {
  await page.goto("/assets/virginia-peninsula-community-college/");
  await expect(page.locator(".location-section")).toContainText("99 College Drive");
  await expect(page.locator(".detail-header")).toContainText("Drone Flight Technician");
  await expect(page.locator('.contact-section a[href="https://www.vpcc.edu/contact-us"]')).toBeVisible();

  await page.goto("/assets/virginia-western-community-college/");
  await expect(page.locator(".overview-section")).toContainText("Autonomous Vehicle Technology");
  await expect(page.locator('.contact-section a[href="mailto:dberry@virginiawestern.edu"]')).toBeVisible();
});

test("the Newport News center maps the building, not a disputed suite", async ({ page }) => {
  await page.goto("/assets/virginia-tech-corporate-research-center-newport-news-and-secure-energy-future-center/");
  const location = page.locator(".location-section");
  await expect(location).toContainText("700 Tech Center Parkway");
  await expect(location).not.toContainText(/Suite 30[15]/i);
  await expect(page.locator('.contact-section a[href="mailto:sefc@vtcrc.com"]')).toBeVisible();
});

test("airport calls use the main line and keep actual extensions separate", async ({ page }) => {
  await page.goto("/assets/winchester-rgnl/");
  await expect(page.locator('.contact-section a[href="tel:540-662-5786"]')).toBeVisible();
  await expect(page.locator(".contact-section")).not.toContainText("5787");

  await page.goto("/assets/washington-execstafford-rgnl/");
  await expect(page.locator('.contact-section a[href="tel:540-658-1212"]')).toBeVisible();
  await expect(page.locator(".contact-section")).toContainText("extension 200");
});
