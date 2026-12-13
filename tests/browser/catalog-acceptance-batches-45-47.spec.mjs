import { expect, test } from "@playwright/test";

test("training pages distinguish campus addresses from upcoming flight classes", async ({ page }) => {
  await page.goto("/assets/southwest-virginia-community-college/");
  await expect(page.locator(".location-section")).toContainText("724 Dr. Charles R. King Road");
  await expect(page.locator(".location-section")).toContainText("Southern Gap");
  await expect(page.locator(".activity-section")).toContainText("no upcoming flight classes");

  await page.goto("/assets/tidewater-community-college/");
  await expect(page.locator(".overview-section")).toContainText("UMS 107");
  await expect(page.locator(".activity-section")).toContainText("2023");
  await expect(page.locator('.contact-section a[href="https://www.tcc.edu/about-TCC/contact-us/"]')).toBeVisible();
});

test("airport inquiries use operator contacts instead of stale manager names", async ({ page }) => {
  for (const [slug, phone] of [
    ["twin-county", "276-728-4504"],
    ["virginia-highlands", "276-628-6030"],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(`.contact-section a[href="tel:${phone}"]`)).toBeVisible();
    await expect(page.locator(".contact-section")).not.toContainText(/Lovie Price|Mickey Hines/);
  }
});

test("the Norfolk office and two port terminals have distinct addresses and a shared service route", async ({ page }) => {
  for (const [slug, address] of [
    ["the-port-of-virginia", "101 West Main Street"],
    ["virginia-inland-port", "7685 Winchester Road"],
    ["virginia-international-gateway", "1000 Virginia International Gateway Boulevard"],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.locator(".location-section")).toContainText(address);
    await expect(page.locator('.contact-section a[href="mailto:povcustomerservice@vit.org"]')).toBeVisible();
  }
});
