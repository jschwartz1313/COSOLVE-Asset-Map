import { expect, test } from "@playwright/test";

test("the cadet research example links to the retained university profile", async ({ page }) => {
  const oldPath = "/assets/vmi-drone-detection-and-counter-uas-research/";
  const parentPath = "/assets/virginia-military-institute/";
  await page.goto(oldPath);
  await expect(page).toHaveURL(parentPath);
  await page.goto("/directory/?q=VMI%20Drone%20Detection%20and%20Counter-UAS%20Research");
  await expect(page.locator(`.directory-row a[href="${parentPath}"]`).first()).toBeVisible();
  await expect(page.locator(`.directory-row a[href="${oldPath}"]`)).toHaveCount(0);
});

test("public office and research links lead to the relevant authority", async ({ page }) => {
  for (const [slug, title, url] of [
    [
      "accomack-county-emergency-management-drone-program",
      "Accomack County Public Safety Drone Team",
      "https://www.accomack.gov/292/Public-Safety",
    ],
    [
      "virginia-tech-alexandria-drone-testing-cage",
      "Virginia Tech Alexandria Drone Testing Cage",
      "https://iac.vt.edu/about/Location.html",
    ],
  ]) {
    await page.goto(`/assets/${slug}/`);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(page.getByRole("link", { name: "Visit website", exact: true })).toHaveAttribute("href", url);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      page.viewportSize().width,
    );
  }
});
